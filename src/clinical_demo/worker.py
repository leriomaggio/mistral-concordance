"""Workflow worker entrypoint. Start with: uv run worker"""

import asyncio

from dotenv import load_dotenv

load_dotenv(override=True)

import mistralai.workflows as workflows

from clinical_demo.workflow import ClinicalGuidelineWorkflow


def main():
    """Start the Workflows worker and register the clinical guideline workflow."""
    asyncio.run(workflows.run_worker([ClinicalGuidelineWorkflow]))


if __name__ == "__main__":
    main()
