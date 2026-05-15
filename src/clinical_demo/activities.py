from datetime import timedelta

import mistralai.workflows as workflows
from mistralai.workflows import Depends

from clinical_demo.models import (
    ConcordanceAssessment,
    JurisdictionResult,
    LocalGenerationResult,
    RetrievedContext,
)
from clinical_demo.settings import Settings, get_settings

# Module-level cache for the MLX model (avoids reloading on every activity call)
_mlx_model = None
_mlx_tokenizer = None


def _get_mlx_model():
    global _mlx_model, _mlx_tokenizer
    if _mlx_model is None:
        from mlx_lm import load

        _mlx_model, _mlx_tokenizer = load(
            "mlx-community/Mistral-7B-Instruct-v0.3-4bit"
        )
    return _mlx_model, _mlx_tokenizer


@workflows.activity()
async def retrieve_from_library(
    question: str,
    jurisdiction: str,
    settings: Settings = Depends(get_settings),
) -> RetrievedContext:
    """Retrieve relevant guideline chunks via a jurisdiction-specific Mistral agent.

    Uses the conversations API which handles DocumentLibraryTool execution
    automatically and returns the final answer in a single round-trip.

    Args:
        question: The clinical question to search for.
        jurisdiction: Jurisdiction key (e.g. "nice-uk"). Resolved to Library/agent
            config via settings.
        settings: Injected application settings.

    Returns:
        RetrievedContext with the extracted text chunks and the source Library ID.
    """
    from mistralai.client import Mistral

    jur = settings.get_jurisdiction(jurisdiction)
    client = Mistral(api_key=settings.mistral_api_key)

    response = client.beta.conversations.start(
        agent_id=jur.agent_id,
        inputs=question,
    )

    # Extract text from MessageOutputEntry items in the response
    content = ""
    for output in response.outputs:
        if getattr(output, "type", None) == "message.output":
            c = output.content
            if isinstance(c, str):
                content = c
            elif isinstance(c, list):
                content = " ".join(
                    chunk.text for chunk in c if hasattr(chunk, "text")
                )
            break

    chunks = [c.strip() for c in content.split("\n\n") if c.strip()]

    return RetrievedContext(chunks=chunks, source=jur.library_id)


@workflows.activity(start_to_close_timeout=timedelta(minutes=3))
async def generate_locally(
    question: str, context_chunks: list[str]
) -> LocalGenerationResult:
    """Generate a one-paragraph summary using local Mistral 7B via MLX.

    Args:
        question: The clinical question being answered.
        context_chunks: Retrieved guideline text chunks to summarise.

    Returns:
        LocalGenerationResult with the summary text and model identifier.
    """
    from mlx_lm import generate

    model, tokenizer = _get_mlx_model()

    context = "\n\n".join(context_chunks)
    messages = [
        {
            "role": "user",
            "content": (
                f"Based on the following clinical guideline excerpts:\n\n"
                f"{context}\n\n"
                f"Answer this question in one concise paragraph: {question}"
            ),
        },
    ]
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )

    summary = generate(model, tokenizer, prompt=prompt, max_tokens=300)

    return LocalGenerationResult(
        summary=summary, model_id="mistral-7b-instruct-v0.3-4bit"
    )


@workflows.activity()
async def assess_concordance(
    question: str,
    results: list[JurisdictionResult],
    settings: Settings = Depends(get_settings),
) -> ConcordanceAssessment:
    """Cross-reference per-jurisdiction summaries using Mistral Medium 3.5.

    Sends all summaries to the cloud model with a structured JSON output
    schema and returns the parsed concordance assessment.

    Args:
        question: The original clinical question.
        results: Per-jurisdiction summaries to cross-reference.
        settings: Injected application settings (provides model name and API key).

    Returns:
        ConcordanceAssessment with score, reasoning, agreements, and differences.
    """
    import json

    from mistralai.client import Mistral

    client = Mistral(api_key=settings.mistral_api_key)

    summaries_block = "\n\n".join(
        f"[{r.jurisdiction}]\n{r.summary}" for r in results
    )

    response = client.chat.complete(
        model=settings.mistral_model,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a clinical guideline analyst. You compare treatment "
                    "recommendations across national guidelines and assess their "
                    "concordance.\n\n"
                    "Respond with a JSON object matching this schema exactly:\n"
                    "{\n"
                    '  "score": "high" | "partial" | "low" | "contradiction",\n'
                    '  "reasoning": "one paragraph explaining the assessment",\n'
                    '  "key_agreements": ["list of points where guidelines agree"],\n'
                    '  "key_differences": ["list of points where guidelines differ"]\n'
                    "}\n\n"
                    "Score definitions:\n"
                    "- high: all jurisdictions substantially agree\n"
                    "- partial: broad agreement with notable differences in detail\n"
                    "- low: significant differences in recommendations\n"
                    "- contradiction: directly conflicting recommendations"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Clinical question: {question}\n\n"
                    f"Per-jurisdiction summaries:\n\n{summaries_block}\n\n"
                    "Assess the concordance across these jurisdictions."
                ),
            },
        ],
    )

    raw = response.choices[0].message.content or "{}"
    parsed = json.loads(raw)

    return ConcordanceAssessment(**parsed)
