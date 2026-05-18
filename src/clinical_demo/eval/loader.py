"""Load and validate the eval question set from YAML.

Supports both v1 (eval_questions_t2dm.yaml) and v2 (eval_questions_t2dm_v2.yaml).
v2 adds expected_dimensions and consistency_flag fields per question.
"""

from pathlib import Path
from typing import Any, Literal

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


class ExpectedDimension(BaseModel):
    """Expected per-dimension concordance assessment for level-2 scoring."""

    assessment: Literal["agree", "partial_agree", "disagree", "not_applicable"]
    evidence: dict[str, Any] | None = None
    rationale: str | None = None


class ConsistencyFlag(BaseModel):
    """Records divergence between the v1 holistic label and the rule-derived label."""

    existing_label: str
    rule_derived_label: str
    analysis: str


class EvalQuestion(BaseModel):
    """A single evaluation question with expected key points, concordance, and dimensions."""

    id: str
    question: str
    jurisdictions: list[str]
    expected_key_points: dict[str, list[ExpectedKeyPoint]]
    expected_concordance: Literal["high", "partial", "contradiction", "not_applicable"]
    concordance_rationale: str
    difficulty: Literal["easy", "medium", "hard"]
    notes: str | None = None
    expected_dimensions: (
        dict[str, ExpectedDimension] | Literal["not_applicable"] | None
    ) = None
    expected_dimensions_rationale: str | None = None
    consistency_flag: ConsistencyFlag | None = None

    @property
    def has_dimensions(self) -> bool:
        """Whether this question has per-dimension expected assessments.

        Returns:
            True if expected_dimensions is a dict (not 'not_applicable' or None).
        """
        return isinstance(self.expected_dimensions, dict)


class EvalQuestionSet(BaseModel):
    """The full evaluation question set with metadata."""

    metadata: dict
    questions: list[EvalQuestion]


def load_question_set(eval_dir: Path, version: str = "v1") -> EvalQuestionSet:
    """Parse and validate the YAML question set.

    Args:
        eval_dir: Path to the eval directory.
        version: "v1" loads eval_questions_t2dm.yaml;
                 "v2" loads eval_questions_t2dm_v2.yaml.

    Returns:
        Validated EvalQuestionSet with metadata and question list.

    Raises:
        FileNotFoundError: If the YAML file is missing.
        ValueError: If any questions fail schema validation or the count
            does not match the metadata declaration.
    """
    filename = (
        "eval_questions_t2dm.yaml" if version == "v1" else "eval_questions_t2dm_v2.yaml"
    )
    path = eval_dir / filename
    if not path.exists():
        raise FileNotFoundError(f"Question set not found: {path}")

    raw = yaml.safe_load(path.read_text())

    errors = []
    questions = []
    for i, q in enumerate(raw.get("questions", [])):
        # Pre-process expected_dimensions: convert dict entries to ExpectedDimension
        raw_dims = q.get("expected_dimensions")
        if isinstance(raw_dims, dict):
            q["expected_dimensions"] = {
                k: ExpectedDimension(**v) if isinstance(v, dict) else v
                for k, v in raw_dims.items()
            }
        # Pre-process consistency_flag
        raw_cf = q.get("consistency_flag")
        if isinstance(raw_cf, dict):
            q["consistency_flag"] = ConsistencyFlag(**raw_cf)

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
