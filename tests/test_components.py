"""Tests for the reusable Streamlit rendering components."""

from clinical_demo.eval.loader import ExpectedDimension
from clinical_demo.components import compute_eval_comparison


def _make_system_dims(**assessments):
    """Create a system dimensions dict from keyword args."""
    return {
        name: {"assessment": val, "reasoning": "test"}
        for name, val in assessments.items()
    }


def _make_expected_dims(**assessments):
    """Create expected dimensions dict from keyword args."""
    return {
        name: ExpectedDimension(assessment=val)
        for name, val in assessments.items()
    }


class TestComputeEvalComparison:
    def test_all_match(self):
        system = _make_system_dims(
            drug_class="agree",
            named_molecules="partial_agree",
            patient_stratification="disagree",
            recommendation_strength="agree",
            contraindications="not_applicable",
        )
        expected = _make_expected_dims(
            drug_class="agree",
            named_molecules="partial_agree",
            patient_stratification="disagree",
            recommendation_strength="agree",
            contraindications="not_applicable",
        )
        comp = compute_eval_comparison(system, expected, "partial", "partial")
        assert comp["l1_match"] is True
        assert comp["l2_matches"] == 5
        assert comp["l2_total"] == 5

    def test_all_miss(self):
        system = _make_system_dims(
            drug_class="disagree",
            named_molecules="agree",
            patient_stratification="agree",
            recommendation_strength="disagree",
            contraindications="agree",
        )
        expected = _make_expected_dims(
            drug_class="agree",
            named_molecules="partial_agree",
            patient_stratification="disagree",
            recommendation_strength="agree",
            contraindications="not_applicable",
        )
        comp = compute_eval_comparison(system, expected, "contradiction", "partial")
        assert comp["l1_match"] is False
        assert comp["l2_matches"] == 0

    def test_mixed(self):
        system = _make_system_dims(
            drug_class="agree",
            named_molecules="disagree",
            patient_stratification="agree",
            recommendation_strength="agree",
            contraindications="not_applicable",
        )
        expected = _make_expected_dims(
            drug_class="agree",
            named_molecules="partial_agree",
            patient_stratification="agree",
            recommendation_strength="agree",
            contraindications="not_applicable",
        )
        comp = compute_eval_comparison(system, expected, "partial", "partial")
        assert comp["l2_matches"] == 4
        assert comp["l2_total"] == 5

    def test_missing_system_dimension(self):
        system = _make_system_dims(drug_class="agree")
        expected = _make_expected_dims(
            drug_class="agree",
            named_molecules="partial_agree",
        )
        comp = compute_eval_comparison(system, expected, "high", "high")
        nm = next(d for d in comp["per_dimension"] if d["name"] == "named_molecules")
        assert nm["system"] == "missing"
        assert nm["match"] is False

    def test_l1_mismatch(self):
        system = _make_system_dims(drug_class="agree")
        expected = _make_expected_dims(drug_class="agree")
        comp = compute_eval_comparison(system, expected, "high", "contradiction")
        assert comp["l1_match"] is False
        assert comp["l2_matches"] == 1

    def test_empty_dimensions(self):
        comp = compute_eval_comparison({}, {}, "high", "high")
        assert comp["l1_match"] is True
        assert comp["l2_matches"] == 0
        assert comp["l2_total"] == 0
