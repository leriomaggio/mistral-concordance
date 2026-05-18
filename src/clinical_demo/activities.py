import json
from datetime import timedelta

import mlx.core as mx
import mistralai.workflows as workflows
from mistralai.client import Mistral
from mistralai.workflows import Depends  # dependency injection for settings
from mlx_lm import generate, load
from mlx_lm.sample_utils import (
    make_sampler,
)  # reproducible sampling with temperature and seed

from clinical_demo.models import (
    DIMENSIONS,  # evaluation dimensions for concordance assessment
    ConcordanceAssessment,
    DimensionResult,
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
        _mlx_model, _mlx_tokenizer = load("mlx-community/Mistral-7B-Instruct-v0.3-4bit")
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

    Determinism note: the conversations API does not accept completion_args
    when called with an agent_id. Temperature and seed are controlled by
    the agent's configuration at creation time, not at query time.

    Args:
        question: The clinical question to search for.
        jurisdiction: Jurisdiction key (e.g. "nice-uk"). Resolved to Library/agent
            config via settings.
        settings: Injected application settings.

    Returns:
        RetrievedContext with the extracted text chunks and the source Library ID.
    """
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
                content = " ".join(chunk.text for chunk in c if hasattr(chunk, "text"))
            break

    # Chunking
    chunks = [c.strip() for c in content.split("\n\n") if c.strip()]
    return RetrievedContext(chunks=chunks, source=jur.library_id)


@workflows.activity(start_to_close_timeout=timedelta(minutes=3))
async def generate_locally(
    question: str,
    context_chunks: list[str],
    settings: Settings = Depends(get_settings),
) -> LocalGenerationResult:
    """Generate a one-paragraph summary using local Mistral 7B via MLX.

    Seeds the MLX random number generator and sets temperature=0 for
    reproducibility. Local determinism depends on MLX kernel scheduling;
    results are reproducible in practice on the same hardware but not
    guaranteed across different hardware configurations.

    Args:
        question: The clinical question being answered.
        context_chunks: Retrieved guideline text chunks to summarise.
        settings: Injected application settings (provides temperature and seed).

    Returns:
        LocalGenerationResult with the summary text and model identifier.
    """
    mx.random.seed(settings.llm_random_seed)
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

    sampler = make_sampler(temp=settings.llm_temperature)
    summary = generate(
        model,
        tokenizer,
        prompt=prompt,
        max_tokens=300,
        sampler=sampler,
    )

    return LocalGenerationResult(
        summary=summary, model_id="mistral-7b-instruct-v0.3-4bit"
    )


def _aggregate_dimensions(dimensions: dict[str, DimensionResult]) -> str:
    """Stage B: deterministic aggregation of per-dimension assessments.

    Aggregation rule:
        all agree or not_applicable           -> high
        any disagree                          -> contradiction
        mix of agree / partial_agree / n/a    -> partial

    Args:
        dimensions: Dict mapping dimension name to DimensionResult.

    Returns:
        Concordance label: "high", "partial", or "contradiction".
    """
    assessments = [d.assessment for d in dimensions.values()]
    if not assessments:
        return "partial"
    if any(a == "disagree" for a in assessments):
        return "contradiction"
    if all(a in ("agree", "not_applicable") for a in assessments):
        return "high"
    return "partial"


@workflows.activity()
async def assess_concordance(
    question: str,
    results: list[JurisdictionResult],
    settings: Settings = Depends(get_settings),
) -> ConcordanceAssessment:
    """Two-stage concordance assessment.

    Stage A: LLM (Mistral Medium) produces per-dimension assessments across
    five dimensions (drug_class, named_molecules, patient_stratification,
    recommendation_strength, contraindications).

    Stage B: Deterministic Python rule aggregates per-dimension assessments
    into the final concordance label.

    Temperature and random_seed are set via settings for reproducibility.
    Cloud-side determinism is not guaranteed even with temperature=0 and
    a fixed seed due to provider-side batching.

    Args:
        question: The original clinical question.
        results: Per-jurisdiction summaries to cross-reference.
        settings: Injected application settings (provides model name and API key).

    Returns:
        ConcordanceAssessment with per-dimension results and aggregated score.
    """
    client = Mistral(api_key=settings.mistral_api_key)

    summaries_block = "\n\n".join(f"[{r.jurisdiction}]\n{r.summary}" for r in results)

    dimensions_schema = ", ".join(f'"{d}"' for d in DIMENSIONS)

    response = client.chat.complete(
        model=settings.mistral_model,
        temperature=settings.llm_temperature,
        random_seed=settings.llm_random_seed,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a clinical guideline analyst. You compare treatment "
                    "recommendations across national guidelines.\n\n"
                    "Assess concordance across five dimensions. For each dimension, "
                    "assign one of: agree, partial_agree, disagree, not_applicable.\n\n"
                    "Dimensions:\n"
                    "- drug_class: do the guidelines recommend the same drug class(es) "
                    "at this stage? Include sequencing (mono vs combo, line-of-therapy).\n"
                    "- named_molecules: do they name the same specific molecules?\n"
                    "- patient_stratification: do they use the same eligibility criteria "
                    "(LVEF threshold, age, eGFR, BMI, etc.)?\n"
                    "- recommendation_strength: are the recommendation strengths "
                    "comparable (HAS grade A/B/C/AE, NICE offer/consider, G-BA soll/sollte/kann)?\n"
                    "- contraindications: do they flag the same safety warnings "
                    "and contraindications?\n\n"
                    "Respond with a JSON object matching this schema exactly:\n"
                    "{\n"
                    '  "dimensions": {\n'
                    f"    // one entry per dimension: {dimensions_schema}\n"
                    '    "<dimension_name>": {{\n'
                    '      "assessment": "agree" | "partial_agree" | "disagree" | "not_applicable",\n'
                    '      "reasoning": "one sentence explaining this dimension\'s assessment"\n'
                    "    }}\n"
                    "  },\n"
                    '  "key_agreements": ["points where guidelines agree"],\n'
                    '  "key_differences": ["points where guidelines differ"]\n'
                    "}\n\n"
                    "Assessment definitions:\n"
                    "- agree: all jurisdictions substantially align on this dimension\n"
                    "- partial_agree: broad alignment with notable differences in detail\n"
                    "- disagree: materially different positions on this dimension\n"
                    "- not_applicable: this dimension is not relevant to the question"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Clinical question: {question}\n\n"
                    f"Per-jurisdiction summaries:\n\n{summaries_block}\n\n"
                    "Assess concordance across the five dimensions."
                ),
            },
        ],
    )

    raw = response.choices[0].message.content or "{}"
    parsed = json.loads(raw)

    # Parse per-dimension results from Stage A
    raw_dims = parsed.get("dimensions", {})
    dimensions = {}
    for dim_name in DIMENSIONS:
        if dim_name in raw_dims:
            d = raw_dims[dim_name]
            dimensions[dim_name] = DimensionResult(
                assessment=d.get("assessment", "not_applicable"),
                reasoning=d.get("reasoning", ""),
            )
        else:
            dimensions[dim_name] = DimensionResult(assessment="not_applicable")

    # Stage B: deterministic aggregation
    score = _aggregate_dimensions(dimensions)

    return ConcordanceAssessment(
        score=score,
        reasoning=f"Aggregated from per-dimension assessments via deterministic rule.",
        key_agreements=parsed.get("key_agreements", []),
        key_differences=parsed.get("key_differences", []),
        dimensions=dimensions,
    )
