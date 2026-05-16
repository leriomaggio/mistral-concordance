"""Tests for the v2 evaluation question set loader."""

from pathlib import Path

from clinical_demo.eval.loader import load_question_set


EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"


def test_load_v2_question_set():
    qs = load_question_set(EVAL_DIR, version="v2")
    assert len(qs.questions) == 17


def test_v2_has_expected_dimensions():
    qs = load_question_set(EVAL_DIR, version="v2")
    q01 = qs.questions[0]
    assert q01.has_dimensions
    assert "drug_class" in q01.expected_dimensions
    assert q01.expected_dimensions["drug_class"].assessment == "disagree"


def test_v2_q17_dimensions_not_applicable():
    qs = load_question_set(EVAL_DIR, version="v2")
    q17 = [q for q in qs.questions if q.id.startswith("q17")][0]
    assert not q17.has_dimensions
    assert q17.expected_dimensions == "not_applicable"


def test_v2_consistency_flags():
    qs = load_question_set(EVAL_DIR, version="v2")
    flagged = [q for q in qs.questions if q.consistency_flag is not None]
    assert len(flagged) == 4
    for q in flagged:
        assert q.consistency_flag.existing_label in ("high", "partial", "contradiction")
        assert q.consistency_flag.rule_derived_label in ("high", "partial", "contradiction")


def test_v2_all_pan_jurisdictional_have_dimensions():
    qs = load_question_set(EVAL_DIR, version="v2")
    for q in qs.questions:
        if len(q.jurisdictions) == 3:
            assert q.has_dimensions, f"{q.id} is pan-jurisdictional but has no dimensions"


def test_v2_dimension_assessment_values():
    qs = load_question_set(EVAL_DIR, version="v2")
    valid = {"agree", "partial_agree", "disagree", "not_applicable"}
    for q in qs.questions:
        if not q.has_dimensions:
            continue
        for dim_name, dim in q.expected_dimensions.items():
            assert dim.assessment in valid, f"{q.id}.{dim_name} has invalid assessment: {dim.assessment}"


def test_v1_still_loads():
    """v1 loader still works with the original file."""
    qs = load_question_set(EVAL_DIR, version="v1")
    assert len(qs.questions) == 17
    # v1 questions should not have dimensions (field is None)
    for q in qs.questions:
        assert q.expected_dimensions is None or not q.has_dimensions
