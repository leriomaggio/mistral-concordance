"""Clinical guideline concordance workflow. Retrieves, summarises, and cross-references guidelines across jurisdictions."""

import mistralai.workflows as workflows
from mistralai.workflows import InteractiveWorkflow, workflow

with workflow.unsafe.imports_passed_through():
    from clinical_demo.activities import (
        assess_concordance,
        generate_locally,
        retrieve_from_library,
    )
    from clinical_demo.models import (
        ClinicianReview,
        ClinicalQuery,
        JurisdictionResult,
        WorkflowResult,
    )


@workflows.workflow.define(
    name="clinical-guideline-review",
    workflow_description=(
        "For each selected jurisdiction, retrieves guideline chunks and "
        "generates a local summary. Cross-references summaries for concordance "
        "via Mistral Medium 3.5. Pauses for clinician review if concordance "
        "is partial or contradictory."
    ),
)
class ClinicalGuidelineWorkflow(InteractiveWorkflow):
    """Orchestrates retrieval, summarisation, concordance, and HITL review."""

    @workflows.workflow.entrypoint
    async def run(self, query: ClinicalQuery) -> WorkflowResult:
        """Run the full concordance pipeline for the given clinical query.

        Args:
            query: Clinical query with question text, jurisdictions, and eval_mode flag.

        Returns:
            WorkflowResult with per-jurisdiction results, concordance assessment,
            and clinician review status.
        """
        jurisdiction_results: list[JurisdictionResult] = []

        for jurisdiction in query.jurisdictions:
            retrieved = await retrieve_from_library(query.question, jurisdiction)
            generation = await generate_locally(query.question, retrieved.chunks)

            jurisdiction_results.append(
                JurisdictionResult(
                    jurisdiction=jurisdiction,
                    retrieved_chunks=retrieved.chunks,
                    summary=generation.summary,
                    model_used=generation.model_id,
                )
            )

        # Cross-reference summaries via Mistral Medium 3.5
        concordance = await assess_concordance(query.question, jurisdiction_results)

        # Only pause for clinician review if concordance is not high
        needs_review = concordance.score in ("partial", "low", "contradiction")
        clinician_approved = None
        clinician_notes = ""

        if needs_review and not query.eval_mode:
            review = await self.wait_for_input(
                ClinicianReview,
                label=(
                    f"Concordance: {concordance.score} — "
                    f"{query.condition} across {', '.join(query.jurisdictions)}"
                ),
            )
            clinician_approved = review.approved
            clinician_notes = review.notes
        elif needs_review and query.eval_mode:
            clinician_approved = True
            clinician_notes = "auto-approved (eval mode)"

        return WorkflowResult(
            query=query.question,
            condition=query.condition,
            jurisdiction_results=jurisdiction_results,
            concordance=concordance,
            clinician_review_required=needs_review,
            clinician_approved=clinician_approved,
            clinician_notes=clinician_notes,
        )
