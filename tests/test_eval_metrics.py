"""Tests for the deterministic evaluation metrics."""

from clinical_demo.eval.loader import Citation, EvalQuestion, ExpectedKeyPoint
from clinical_demo.eval.metrics import (
    compute_citation_faithfulness,
    compute_concordance_accuracy,
    compute_retrieval_recall,
)


def _make_question(
    qid="q_test",
    concordance="high",
    jurisdictions=None,
    key_points=None,
):
    if jurisdictions is None:
        jurisdictions = ["NICE"]
    if key_points is None:
        key_points = {
            "NICE": [
                ExpectedKeyPoint(
                    claim="Metformin is first-line.",
                    citation=Citation(
                        source="NG28", section="1.6", page=1,
                        language="en", quote="Offer metformin as the initial drug treatment.",
                    ),
                )
            ]
        }
    return EvalQuestion(
        id=qid,
        question="What is the first-line treatment?",
        jurisdictions=jurisdictions,
        expected_key_points=key_points,
        expected_concordance=concordance,
        concordance_rationale="test",
        difficulty="easy",
    )


def _make_result(chunks=None, summary="", concordance_score="high"):
    if chunks is None:
        chunks = []
    return {
        "workflow_result": {
            "jurisdiction_results": [
                {
                    "jurisdiction": "nice-uk",
                    "retrieved_chunks": chunks,
                    "summary": summary,
                    "model_used": "test",
                }
            ],
            "concordance": {"score": concordance_score},
        }
    }


class TestRetrievalRecall:
    def test_exact_substring_match(self):
        q = _make_question()
        result = _make_result(chunks=["Offer metformin as the initial drug treatment."])
        recall = compute_retrieval_recall(q, result)
        assert recall["overall_found"] == 1
        assert recall["overall_total"] == 1

    def test_no_match(self):
        q = _make_question()
        result = _make_result(chunks=["Unrelated content about insulin."])
        recall = compute_retrieval_recall(q, result)
        assert recall["overall_found"] == 0
        assert recall["overall_total"] == 1
        assert len(recall["per_jurisdiction"]["NICE"]["misses"]) == 1

    def test_normalised_whitespace_match(self):
        q = _make_question()
        result = _make_result(chunks=["Offer  metformin  as  the  initial  drug  treatment."])
        recall = compute_retrieval_recall(q, result)
        assert recall["overall_found"] == 1

    def test_empty_chunks(self):
        q = _make_question()
        result = _make_result(chunks=[])
        recall = compute_retrieval_recall(q, result)
        assert recall["overall_found"] == 0


class TestCitationFaithfulness:
    def test_supported_sentence(self):
        q = _make_question()
        result = _make_result(
            chunks=["Metformin is recommended as initial treatment for diabetes."],
            summary="Metformin is recommended as initial treatment for diabetes.",
        )
        faith = compute_citation_faithfulness(q, result)
        assert faith["overall_supported"] >= 1

    def test_unsupported_sentence(self):
        q = _make_question()
        result = _make_result(
            chunks=["Information about insulin only."],
            summary="Metformin is the recommended first-line pharmacotherapy.",
        )
        faith = compute_citation_faithfulness(q, result)
        assert faith["overall_supported"] == 0

    def test_empty_summary(self):
        q = _make_question()
        result = _make_result(chunks=["Some chunk."], summary="")
        faith = compute_citation_faithfulness(q, result)
        assert faith["overall_total"] == 0


class TestConcordanceAccuracy:
    def test_correct_match(self):
        q = _make_question(concordance="high")
        result = _make_result(concordance_score="high")
        acc = compute_concordance_accuracy(q, result)
        assert acc["correct"] is True

    def test_incorrect_match(self):
        q = _make_question(concordance="contradiction")
        result = _make_result(concordance_score="partial")
        acc = compute_concordance_accuracy(q, result)
        assert acc["correct"] is False

    def test_not_applicable_returns_none(self):
        q = _make_question(concordance="not_applicable")
        result = _make_result()
        acc = compute_concordance_accuracy(q, result)
        assert acc is None
