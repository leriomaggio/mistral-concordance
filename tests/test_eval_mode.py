"""Tests for the eval mode question loader in the Streamlit app."""

from clinical_demo.app import load_eval_questions


def test_load_eval_questions_returns_17():
    questions = load_eval_questions()
    assert len(questions) == 17


def test_load_eval_questions_label_format():
    questions = load_eval_questions()
    for label, text in questions:
        assert ": " in label, f"Label missing colon separator: {label}"
        prefix = label.split(":")[0]
        assert prefix.startswith("q"), f"Label prefix should start with 'q': {prefix}"
        assert len(text) > 10, f"Question text too short: {text}"


def test_load_eval_questions_unique_labels():
    questions = load_eval_questions()
    labels = [label for label, _ in questions]
    assert len(labels) == len(set(labels))


def test_load_eval_questions_q08_present():
    questions = load_eval_questions()
    q08_labels = [label for label, _ in questions if label.startswith("q08")]
    assert len(q08_labels) == 1
    assert "SGLT-2" in q08_labels[0]
