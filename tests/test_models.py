"""Tests for the Pydantic models."""

from clinical_demo.models import (
    ClinicalQuery,
    ConcordanceAssessment,
    JurisdictionResult,
    WorkflowResult,
)


def test_clinical_query_defaults():
    q = ClinicalQuery(question="test")
    assert q.condition == "type-2-diabetes"
    assert q.jurisdictions == ["nice-uk", "has-france", "iqwig-germany"]
    assert q.eval_mode is False


def test_clinical_query_eval_mode():
    q = ClinicalQuery(question="test", eval_mode=True)
    assert q.eval_mode is True


def test_concordance_assessment_valid_scores():
    for score in ("high", "partial", "low", "contradiction"):
        ca = ConcordanceAssessment(score=score, reasoning="test")
        assert ca.score == score


def test_workflow_result_construction():
    result = WorkflowResult(
        query="test",
        condition="type-2-diabetes",
        jurisdiction_results=[
            JurisdictionResult(
                jurisdiction="nice-uk",
                retrieved_chunks=["chunk1"],
                summary="summary",
                model_used="test-model",
            )
        ],
        concordance=ConcordanceAssessment(score="high", reasoning="agreed"),
        clinician_review_required=False,
    )
    assert len(result.jurisdiction_results) == 1
    assert result.clinician_approved is None
    assert result.clinician_notes == ""
