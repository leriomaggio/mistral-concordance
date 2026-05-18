"""Pydantic models for workflow inputs, outputs, and concordance assessment."""

from typing import Literal

from pydantic import BaseModel, Field

DimensionAssessment = Literal["agree", "partial_agree", "disagree", "not_applicable"]

DIMENSIONS = [
    "drug_class",
    "named_molecules",
    "patient_stratification",
    "recommendation_strength",
    "contraindications",
]


class ClinicalQuery(BaseModel):
    """Input to the workflow."""

    question: str = Field(description="Free-text clinical question")
    condition: str = Field(default="type-2-diabetes")
    jurisdictions: list[str] = Field(
        default_factory=lambda: ["nice-uk", "has-france", "iqwig-germany"]
    )
    eval_mode: bool = Field(
        default=False, description="Skip HITL pause when running eval"
    )


class RetrievedContext(BaseModel):
    """Chunks returned by the Library retrieval activity."""

    chunks: list[str] = Field(default_factory=list)
    source: str = Field(default="", description="Library ID or name")


class LocalGenerationResult(BaseModel):
    """Output from local MLX inference."""

    summary: str
    model_id: str = Field(default="mistral-7b-instruct-v0.3-4bit")


class JurisdictionResult(BaseModel):
    """Per-jurisdiction retrieval + generation result."""

    jurisdiction: str
    retrieved_chunks: list[str]
    summary: str
    model_used: str


class DimensionResult(BaseModel):
    """Per-dimension concordance assessment from Stage A (LLM)."""

    assessment: DimensionAssessment
    reasoning: str = ""


class ConcordanceAssessment(BaseModel):
    """Cross-jurisdictional concordance analysis.

    Stage A (LLM) produces per-dimension assessments. Stage B (deterministic
    rule) aggregates them into the final score.

    Aggregation rule:
        all agree or not_applicable           -> high
        any disagree                          -> contradiction
        mix of agree / partial_agree / n/a    -> partial
    """

    score: Literal["high", "partial", "low", "contradiction"]
    reasoning: str = Field(description="Why this score was assigned")
    key_agreements: list[str] = Field(default_factory=list)
    key_differences: list[str] = Field(default_factory=list)
    dimensions: dict[str, DimensionResult] = Field(default_factory=dict)


class ClinicianReview(BaseModel):
    """Schema for the HITL wait_for_input step. The clinician submits this."""

    approved: bool
    notes: str = Field(default="", description="Clinician comments or corrections")


class WorkflowResult(BaseModel):
    """Final output of the workflow."""

    query: str
    condition: str
    jurisdiction_results: list[JurisdictionResult]
    concordance: ConcordanceAssessment
    clinician_review_required: bool
    clinician_approved: bool | None = None
    clinician_notes: str = ""
