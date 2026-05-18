"""Run the eval question set through the workflow and collect results."""

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from mistralai.client import Mistral

from clinical_demo.eval.loader import EvalQuestion

load_dotenv(override=True)

WORKFLOW_NAME = "clinical-guideline-review"

# Map eval YAML jurisdiction keys to workflow jurisdiction keys
JURISDICTION_MAP = {
    "NICE": "nice-uk",
    "HAS": "has-france",
    "IQWIG": "iqwig-germany",
}


def _get_client() -> Mistral:
    return Mistral(api_key=os.environ["MISTRAL_API_KEY"])


def run_question(client: Mistral, question: EvalQuestion, deployment_name: str) -> dict:
    """Trigger the workflow for a single eval question and wait for the result.

    Args:
        client: Mistral API client.
        question: The eval question to run.
        deployment_name: Workflows deployment name to route the execution to.

    Returns:
        Dict with question metadata, the workflow result, and elapsed time.
    """
    workflow_jurisdictions = [JURISDICTION_MAP[j] for j in question.jurisdictions]

    start = time.time()

    result = client.workflows.execute_workflow_and_wait(
        workflow_identifier=WORKFLOW_NAME,
        deployment_name=deployment_name,
        input={
            "question": question.question,
            "condition": "type-2-diabetes",
            "jurisdictions": workflow_jurisdictions,
            "eval_mode": True,
        },
        polling_interval=3,
        max_attempts=120,
    )

    elapsed = time.time() - start

    return {
        "question_id": question.id,
        "question_text": question.question,
        "jurisdictions": question.jurisdictions,
        "expected_concordance": question.expected_concordance,
        "difficulty": question.difficulty,
        "workflow_result": result,
        "elapsed_seconds": round(elapsed, 1),
    }


def run_eval(
    questions: list[EvalQuestion],
    results_dir: Path,
    deployment_name: str,
) -> list[dict]:
    """Run all questions sequentially and save per-question results.

    Args:
        questions: List of eval questions to run.
        results_dir: Directory to write per-question JSON results into.
        deployment_name: Workflows deployment name.

    Returns:
        List of per-question result dicts (same structure as run_question).
    """
    raw_dir = results_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    client = _get_client()
    results = []
    total_start = time.time()

    for i, question in enumerate(questions, 1):
        print(
            f"[{i}/{len(questions)}] {question.id} ({question.difficulty})...",
            end=" ",
            flush=True,
        )

        try:
            result = run_question(client, question, deployment_name)
            print(f"done ({result['elapsed_seconds']}s)")
        except Exception as e:
            print(f"FAILED: {e}")
            result = {
                "question_id": question.id,
                "question_text": question.question,
                "jurisdictions": question.jurisdictions,
                "expected_concordance": question.expected_concordance,
                "difficulty": question.difficulty,
                "workflow_result": None,
                "elapsed_seconds": 0,
                "error": str(e),
            }

        results.append(result)

        # Save per-question result
        out_path = raw_dir / f"{question.id}.json"
        out_path.write_text(json.dumps(result, indent=2, default=str))

    total_elapsed = time.time() - total_start
    print(f"\nTotal: {total_elapsed:.0f}s for {len(questions)} questions")

    return results
