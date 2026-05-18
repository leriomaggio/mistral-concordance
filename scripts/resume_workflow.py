"""Resume a workflow paused on wait_for_input by submitting a ClinicianReview.

Usage:
    uv run python scripts/resume_workflow.py <execution_id> [--reject] [--notes "..."]
"""

import argparse
import os
import sys

from dotenv import load_dotenv
from mistralai.client import Mistral

load_dotenv(override=True)


def main():
    parser = argparse.ArgumentParser(description="Resume a paused workflow execution")
    parser.add_argument(
        "execution_id", help="Workflow execution ID (from Console or Streamlit)"
    )
    parser.add_argument(
        "--reject", action="store_true", help="Reject instead of approve"
    )
    parser.add_argument("--notes", default="", help="Clinician notes")
    parser.add_argument(
        "--task-id", default=None, help="Task ID (auto-detected if omitted)"
    )
    args = parser.parse_args()

    api_key = os.environ.get("MISTRAL_API_KEY")
    if not api_key:
        print("MISTRAL_API_KEY not set.")
        sys.exit(1)

    client = Mistral(api_key=api_key)
    task_id = args.task_id

    if not task_id:
        print("Querying pending inputs...")
        query_resp = client.workflows.executions.query_workflow_execution(
            execution_id=args.execution_id,
            name="__get_pending_inputs",
        )
        pending = query_resp.result.get("pending_inputs", [])
        if not pending:
            print("No pending inputs found. The workflow may have already resumed.")
            sys.exit(0)
        task_id = pending[0]["task_id"]
        print(f"Found pending input: task_id={task_id}")

    action = "rejection" if args.reject else "approval"
    print(f"Submitting {action}...")

    client.workflows.executions.update_workflow_execution(
        execution_id=args.execution_id,
        name="__submit_input",
        input={
            "task_id": task_id,
            "input": {"approved": not args.reject, "notes": args.notes},
        },
    )
    print("Workflow resumed.")


if __name__ == "__main__":
    main()
