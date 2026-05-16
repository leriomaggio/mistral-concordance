"""Load and validate the eval question set from YAML."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ValidationError


class Citation(BaseModel):
    """Source reference for an expected key point."""

    source: str
    section: str
    page: int
    language: str
    quote: str
    grade: str | None = None
    version_tag: str | None = None


class ExpectedKeyPoint(BaseModel):
    """A single ground-truth claim with its verbatim citation."""

    claim: str
    citation: Citation
    presence: str | None = None


class EvalQuestion(BaseModel):
    """A single evaluation question with expected key points and concordance."""

    id: str
    question: str
    jurisdictions: list[str]
    expected_key_points: dict[str, list[ExpectedKeyPoint]]
    expected_concordance: Literal["high", "partial", "contradiction", "not_applicable"]
    concordance_rationale: str
    difficulty: Literal["easy", "medium", "hard"]
    notes: str | None = None


class EvalQuestionSet(BaseModel):
    """The full evaluation question set with metadata."""

    metadata: dict
    questions: list[EvalQuestion]


def load_question_set(eval_dir: Path) -> EvalQuestionSet:
    """Parse and validate the YAML question set.

    Args:
        eval_dir: Path to the eval directory containing eval_questions_t2dm.yaml.

    Returns:
        Validated EvalQuestionSet with metadata and question list.

    Raises:
        FileNotFoundError: If the YAML file is missing.
        ValueError: If any questions fail schema validation or the count
            does not match the metadata declaration.
    """
    path = eval_dir / "eval_questions_t2dm.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Question set not found: {path}")

    raw = yaml.safe_load(path.read_text())

    errors = []
    questions = []
    for i, q in enumerate(raw.get("questions", [])):
        try:
            questions.append(EvalQuestion(**q))
        except ValidationError as e:
            errors.append(f"Question {i} ({q.get('id', '?')}): {e}")

    if errors:
        msg = f"{len(errors)} validation error(s):\n" + "\n".join(errors)
        raise ValueError(msg)

    qs = EvalQuestionSet(metadata=raw.get("metadata", {}), questions=questions)

    expected_count = qs.metadata.get("question_count")
    if expected_count and len(qs.questions) != expected_count:
        raise ValueError(
            f"Metadata declares {expected_count} questions but {len(qs.questions)} found"
        )

    return qs
