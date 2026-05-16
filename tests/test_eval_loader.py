"""Tests for the evaluation question set loader."""

from pathlib import Path

import pytest

from clinical_demo.eval.loader import load_question_set


EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"


def test_load_question_set():
    qs = load_question_set(EVAL_DIR)
    assert len(qs.questions) == 17


def test_question_ids_unique():
    qs = load_question_set(EVAL_DIR)
    ids = [q.id for q in qs.questions]
    assert len(ids) == len(set(ids))


def test_concordance_distribution():
    qs = load_question_set(EVAL_DIR)
    labels = [q.expected_concordance for q in qs.questions]
    assert labels.count("contradiction") == 7
    assert labels.count("partial") == 5
    assert labels.count("high") == 4
    assert labels.count("not_applicable") == 1


def test_difficulty_distribution():
    qs = load_question_set(EVAL_DIR)
    diffs = [q.difficulty for q in qs.questions]
    assert diffs.count("easy") == 4
    assert diffs.count("medium") == 8
    assert diffs.count("hard") == 5


def test_q17_is_single_jurisdiction():
    qs = load_question_set(EVAL_DIR)
    q17 = [q for q in qs.questions if q.id.startswith("q17")][0]
    assert q17.jurisdictions == ["HAS"]
    assert q17.expected_concordance == "not_applicable"


def test_q06_has_not_addressed_explicitly():
    qs = load_question_set(EVAL_DIR)
    q06 = [q for q in qs.questions if q.id.startswith("q06")][0]
    nice_points = q06.expected_key_points["NICE"]
    has_presence = any(kp.presence == "not_addressed_explicitly" for kp in nice_points)
    assert has_presence


def test_all_questions_have_key_points():
    qs = load_question_set(EVAL_DIR)
    for q in qs.questions:
        total = sum(len(v) for v in q.expected_key_points.values())
        assert total > 0, f"{q.id} has no expected key points"


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_question_set(Path("/nonexistent"))
