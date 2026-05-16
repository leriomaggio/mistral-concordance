"""Tests for level-2 per-dimension concordance scoring."""

from clinical_demo.eval.loader import EvalQuestion, ExpectedDimension
from clinical_demo.eval.metrics_v2 import compute_level2_aggregate, compute_level2_per_question


def _make_question(
    qid="q_test",
    concordance="partial",
    dimensions=None,
    consistency_flag=None,
):
    """Create a minimal EvalQuestion for testing."""
    if dimensions is None:
        dimensions = {
            "drug_class": ExpectedDimension(assessment="agree"),
            "named_molecules": ExpectedDimension(assessment="partial_agree"),
            "patient_stratification": ExpectedDimension(assessment="disagree"),
            "recommendation_strength": ExpectedDimension(assessment="agree"),
            "contraindications": ExpectedDimension(assessment="not_applicable"),
        }
    return EvalQuestion(
        id=qid,
        question="Test question",
        jurisdictions=["NICE", "HAS", "IQWIG"],
        expected_key_points={"NICE": []},
        expected_concordance=concordance,
        concordance_rationale="test",
        difficulty="medium",
        expected_dimensions=dimensions,
        consistency_flag=consistency_flag,
    )


def _make_result(dim_assessments=None, error=False):
    """Create a minimal workflow result dict for testing."""
    if error:
        return {"error": "workflow failed", "workflow_result": None, "question_id": "q_test"}
    if dim_assessments is None:
        dim_assessments = {}
    return {
        "workflow_result": {
            "concordance": {
                "score": "partial",
                "dimensions": {
                    name: {"assessment": val, "reasoning": "test"}
                    for name, val in dim_assessments.items()
                },
            },
        },
    }


class TestLevel2PerQuestion:
    def test_all_match(self):
        q = _make_question()
        result = _make_result({
            "drug_class": "agree",
            "named_molecules": "partial_agree",
            "patient_stratification": "disagree",
            "recommendation_strength": "agree",
            "contraindications": "not_applicable",
        })
        score = compute_level2_per_question(q, result)
        assert score["matches"] == 5
        assert score["total"] == 5
        assert score["accuracy"] == 1.0

    def test_all_miss(self):
        q = _make_question()
        result = _make_result({
            "drug_class": "disagree",
            "named_molecules": "disagree",
            "patient_stratification": "agree",
            "recommendation_strength": "disagree",
            "contraindications": "agree",
        })
        score = compute_level2_per_question(q, result)
        assert score["matches"] == 0
        assert score["total"] == 5

    def test_mixed(self):
        q = _make_question()
        result = _make_result({
            "drug_class": "agree",          # match (expected: agree)
            "named_molecules": "disagree",  # miss (expected: partial_agree)
            "patient_stratification": "disagree",  # match (expected: disagree)
            "recommendation_strength": "agree",    # match (expected: agree)
            "contraindications": "not_applicable", # match (expected: not_applicable)
        })
        score = compute_level2_per_question(q, result)
        assert score["matches"] == 4
        assert score["total"] == 5

    def test_dimension_missing_from_system(self):
        q = _make_question()
        result = _make_result({
            "drug_class": "agree",
            # named_molecules missing
            "patient_stratification": "disagree",
            "recommendation_strength": "agree",
            "contraindications": "not_applicable",
        })
        score = compute_level2_per_question(q, result)
        assert score["per_dimension"]["named_molecules"]["predicted"] == "missing"
        assert score["per_dimension"]["named_molecules"]["match"] is False

    def test_not_applicable_question_returns_none(self):
        q = EvalQuestion(
            id="q17",
            question="Test",
            jurisdictions=["HAS"],
            expected_key_points={"HAS": []},
            expected_concordance="not_applicable",
            concordance_rationale="test",
            difficulty="medium",
            expected_dimensions="not_applicable",
        )
        result = _make_result({})
        assert compute_level2_per_question(q, result) is None

    def test_workflow_error(self):
        q = _make_question()
        result = _make_result(error=True)
        score = compute_level2_per_question(q, result)
        assert score["error"] is True

    def test_consistency_flag_propagated(self):
        from clinical_demo.eval.loader import ConsistencyFlag
        cf = ConsistencyFlag(existing_label="high", rule_derived_label="partial", analysis="test")
        q = _make_question(consistency_flag=cf)
        result = _make_result({
            "drug_class": "agree",
            "named_molecules": "partial_agree",
            "patient_stratification": "disagree",
            "recommendation_strength": "agree",
            "contraindications": "not_applicable",
        })
        score = compute_level2_per_question(q, result)
        assert score["consistency_flag"] is True


class TestLevel2Aggregate:
    def test_basic_aggregate(self):
        q1 = _make_question(qid="q01")
        q2 = _make_question(qid="q02")
        r1 = _make_result({
            "drug_class": "agree",
            "named_molecules": "partial_agree",
            "patient_stratification": "disagree",
            "recommendation_strength": "agree",
            "contraindications": "not_applicable",
        })
        r2 = _make_result({
            "drug_class": "disagree",
            "named_molecules": "partial_agree",
            "patient_stratification": "disagree",
            "recommendation_strength": "disagree",
            "contraindications": "not_applicable",
        })
        agg = compute_level2_aggregate([q1, q2], [r1, r2])
        assert agg["overall_total"] == 10
        assert agg["overall_matches"] == 8  # q1: 5/5 match, q2: 3/5 match
        assert agg["skipped"] == 0
        assert agg["errors"] == 0
        assert agg["per_dimension"]["drug_class"]["matches"] == 1
        assert agg["per_dimension"]["drug_class"]["total"] == 2

    def test_skipped_question(self):
        q_skip = EvalQuestion(
            id="q17",
            question="Test",
            jurisdictions=["HAS"],
            expected_key_points={"HAS": []},
            expected_concordance="not_applicable",
            concordance_rationale="test",
            difficulty="medium",
            expected_dimensions="not_applicable",
        )
        agg = compute_level2_aggregate([q_skip], [_make_result({})])
        assert agg["skipped"] == 1
        assert agg["overall_total"] == 0

    def test_error_question(self):
        q = _make_question()
        agg = compute_level2_aggregate([q], [_make_result(error=True)])
        assert agg["errors"] == 1
        assert agg["overall_total"] == 0

    def test_reproducibility(self):
        """Same inputs produce identical results."""
        q = _make_question()
        result = _make_result({
            "drug_class": "agree",
            "named_molecules": "partial_agree",
            "patient_stratification": "disagree",
            "recommendation_strength": "agree",
            "contraindications": "not_applicable",
        })
        agg1 = compute_level2_aggregate([q], [result])
        agg2 = compute_level2_aggregate([q], [result])
        assert agg1["overall_matches"] == agg2["overall_matches"]
        assert agg1["overall_accuracy"] == agg2["overall_accuracy"]
        assert agg1["per_dimension"] == agg2["per_dimension"]
