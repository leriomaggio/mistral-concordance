"""Level-2 evaluation metrics: per-dimension concordance scoring.

Scores the system's per-dimension assessments against the v2 ground truth.
All scoring is deterministic (exact match on the four-value enum).
No LLM-as-judge.

Scoring rules:
    Match = system assessment equals expected assessment (exact match).
    Miss = anything else, including the system producing no assessment.

Questions with expected_dimensions == "not_applicable" are skipped.
Questions where the workflow failed are marked as errors, not misses.
"""

from clinical_demo.eval.loader import EvalQuestion
from clinical_demo.models import DIMENSIONS


def compute_level2_per_question(
    question: EvalQuestion,
    result: dict,
) -> dict | None:
    """Compute level-2 per-dimension scoring for a single question.

    Args:
        question: The eval question with expected_dimensions.
        result: The workflow result dict containing concordance.dimensions.

    Returns:
        Dict with per-dimension match results, or None if the question
        has no expected dimensions (not_applicable or sub-pan-jurisdictional).
        Returns {"error": True} if the workflow failed for this question.
    """
    if not question.has_dimensions:
        return None

    if result.get("error") or not result.get("workflow_result"):
        return {"error": True, "question_id": question.id}

    concordance = result.get("workflow_result", {}).get("concordance", {})
    system_dims = concordance.get("dimensions", {})

    per_dim = {}
    matches = 0
    total = 0

    for dim_name in DIMENSIONS:
        expected_dim = question.expected_dimensions.get(dim_name)
        if expected_dim is None:
            continue

        expected_assessment = expected_dim.assessment
        system_dim = system_dims.get(dim_name, {})
        system_assessment = (
            system_dim.get("assessment", "") if isinstance(system_dim, dict) else ""
        )

        matched = system_assessment == expected_assessment
        per_dim[dim_name] = {
            "expected": expected_assessment,
            "predicted": system_assessment or "missing",
            "match": matched,
        }
        total += 1
        if matched:
            matches += 1

    return {
        "question_id": question.id,
        "per_dimension": per_dim,
        "matches": matches,
        "total": total,
        "accuracy": matches / total if total > 0 else 0.0,
        "consistency_flag": question.consistency_flag is not None,
        "error": False,
    }


def compute_level2_aggregate(
    questions: list[EvalQuestion],
    results: list[dict],
) -> dict:
    """Compute aggregate level-2 metrics across all questions.

    Args:
        questions: List of eval questions.
        results: Per-question workflow result dicts (same order as questions).

    Returns:
        Dict with:
            per_question: list of per-question level-2 results
            per_dimension: dict of {dimension: {matches, total, accuracy}}
            overall_matches: total matches across all (question, dimension) pairs
            overall_total: total assessable pairs
            overall_accuracy: overall_matches / overall_total
            skipped: count of questions skipped (not_applicable)
            errors: count of questions with workflow errors
    """
    per_question = []
    per_dimension = {d: {"matches": 0, "total": 0} for d in DIMENSIONS}
    overall_matches = 0
    overall_total = 0
    skipped = 0
    errors = 0

    for question, result in zip(questions, results):
        q_result = compute_level2_per_question(question, result)

        if q_result is None:
            skipped += 1
            continue

        if q_result.get("error"):
            errors += 1
            per_question.append(q_result)
            continue

        per_question.append(q_result)
        overall_matches += q_result["matches"]
        overall_total += q_result["total"]

        for dim_name, dim_result in q_result["per_dimension"].items():
            per_dimension[dim_name]["total"] += 1
            if dim_result["match"]:
                per_dimension[dim_name]["matches"] += 1

    # Compute per-dimension accuracy
    for dim_name in DIMENSIONS:
        d = per_dimension[dim_name]
        d["accuracy"] = d["matches"] / d["total"] if d["total"] > 0 else 0.0

    return {
        "per_question": per_question,
        "per_dimension": per_dimension,
        "overall_matches": overall_matches,
        "overall_total": overall_total,
        "overall_accuracy": (
            overall_matches / overall_total if overall_total > 0 else 0.0
        ),
        "skipped": skipped,
        "errors": errors,
    }
