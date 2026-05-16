"""Tests for the eval mode question loading in the Streamlit app."""

from clinical_demo.app import load_eval_question_set


def test_load_eval_questions_returns_17():
    questions = load_eval_question_set()
    assert len(questions) == 17


def test_load_eval_questions_have_ids():
    questions = load_eval_question_set()
    for q in questions:
        assert q.id.startswith("q")
        assert len(q.question) > 10


def test_load_eval_questions_unique_ids():
    questions = load_eval_question_set()
    ids = [q.id for q in questions]
    assert len(ids) == len(set(ids))


def test_load_eval_questions_q08_present():
    questions = load_eval_question_set()
    q08 = [q for q in questions if q.id.startswith("q08")]
    assert len(q08) == 1
    assert "SGLT-2" in q08[0].question


def test_load_eval_questions_have_dimensions():
    questions = load_eval_question_set()
    with_dims = [q for q in questions if q.has_dimensions]
    assert len(with_dims) == 16  # all except q17
