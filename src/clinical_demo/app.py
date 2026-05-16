"""Streamlit UI for the clinical guideline navigator.

Run with: uv run streamlit run src/clinical_demo/app.py
"""

import os
import time
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv
from mistralai.client import Mistral

from clinical_demo.telemetry import render_telemetry

load_dotenv(override=True)

WORKFLOW_NAME = "clinical-guideline-review"
DEPLOYMENT_NAME = os.environ.get("DEPLOYMENT_NAME", "clinical-guideline-demo")
EVAL_MODE = os.environ.get("EVAL_MODE", "").lower() in ("1", "true", "yes")

JURISDICTIONS = {
    "nice-uk": "NICE (UK)",
    "has-france": "HAS (France)",
    "iqwig-germany": "IQWiG/G-BA (Germany)",
}

CONCORDANCE_COLORS = {
    "high": "green",
    "partial": "orange",
    "low": "red",
    "contradiction": "red",
}



def load_eval_questions() -> list[tuple[str, str]]:
    """Load eval question labels and texts for the dropdown.

    Returns:
        List of (label, question_text) tuples. The label format is
        "qXX: question text" for display in the selectbox.
    """
    from clinical_demo.eval.loader import load_question_set
    from clinical_demo.settings import _find_project_root

    eval_dir = _find_project_root() / "eval"
    qs = load_question_set(eval_dir)
    return [
        (f"{q.id.split('_')[0]}: {q.question}", q.question)
        for q in qs.questions
    ]


def get_client() -> Mistral:
    """Create a Mistral API client from the environment."""
    return Mistral(api_key=os.environ["MISTRAL_API_KEY"])


def trigger_workflow(client: Mistral, question: str, condition: str, jurisdictions: list[str]) -> str:
    """Start a workflow execution and return the execution ID.

    Args:
        client: Mistral API client.
        question: Free-text clinical question.
        condition: Clinical condition identifier (e.g. "type-2-diabetes").
        jurisdictions: List of jurisdiction keys to query.

    Returns:
        The execution ID string for the started workflow.
    """
    response = client.workflows.execute_workflow(
        workflow_identifier=WORKFLOW_NAME,
        deployment_name=DEPLOYMENT_NAME,
        input={
            "question": question,
            "condition": condition,
            "jurisdictions": jurisdictions,
        },
    )
    return response.execution_id


def _fetch_history_events(execution_id: str) -> list[dict]:
    """Fetch raw Temporal history events via the Mistral REST API.

    Used by poll_with_progress to track activity starts and completions
    and render per-jurisdiction progress messages in the Streamlit status widget.
    """
    resp = httpx.get(
        f"https://api.mistral.ai/v1/workflows/executions/{execution_id}/history",
        headers={"Authorization": f"Bearer {os.environ['MISTRAL_API_KEY']}"},
        timeout=15,
    )
    if resp.status_code == 200:
        return resp.json().get("events", [])
    return []


def poll_with_progress(client: Mistral, execution_id: str, status_container, jurisdictions: list[str]):
    """Poll execution status and show high-level progress per jurisdiction.

    Reads the Temporal execution history on each poll cycle to detect
    activity starts and completions. Renders per-jurisdiction retrieval
    messages and a concordance completion message.

    Args:
        client: Mistral API client.
        execution_id: The workflow execution to monitor.
        status_container: Streamlit container to write progress messages into.
        jurisdictions: Ordered list of jurisdiction keys (used to label progress).

    Returns:
        Final status string: "COMPLETED", "FAILED", "TERMINATED",
        "CANCELED", or "WAITING_FOR_INPUT".
    """
    seen_event_ids: set[str] = set()
    scheduled_activities: dict[str, str] = {}  # eventId -> activity name
    retrieve_count = 0  # tracks which jurisdiction we're on
    shown_messages: set[str] = set()

    def show(msg: str):
        """Write a progress message to the status container, deduplicating repeats."""
        if msg not in shown_messages:
            shown_messages.add(msg)
            status_container.write(msg)

    while True:
        execution = client.workflows.executions.get_workflow_execution(
            execution_id=execution_id
        )

        # Process history for progress
        events = _fetch_history_events(execution_id)
        for e in events:
            eid = e.get("eventId")
            if eid in seen_event_ids:
                continue
            seen_event_ids.add(eid)
            et = e.get("eventType", "")

            if et == "EVENT_TYPE_ACTIVITY_TASK_SCHEDULED":
                attrs = e.get("activityTaskScheduledEventAttributes", {})
                name = attrs.get("activityType", {}).get("name", "")
                scheduled_activities[eid] = name

                if name == "retrieve_from_library":
                    if retrieve_count < len(jurisdictions):
                        jur_key = jurisdictions[retrieve_count]
                        jur_label = JURISDICTIONS.get(jur_key, jur_key)
                        show(f"Retrieving from **{jur_label}**...")
                    retrieve_count += 1

                elif name == "assess_concordance":
                    show("Checking concordance...")

            elif et == "EVENT_TYPE_ACTIVITY_TASK_COMPLETED":
                attrs = e.get("activityTaskCompletedEventAttributes", {})
                sched_id = str(attrs.get("scheduledEventId", ""))
                name = scheduled_activities.get(sched_id, "")

                if name == "assess_concordance":
                    show(":white_check_mark: Concordance assessed")

        if execution.status in ("COMPLETED", "FAILED", "TERMINATED", "CANCELED"):
            return execution.status

        # Check for HITL pause
        try:
            query_resp = client.workflows.executions.query_workflow_execution(
                execution_id=execution_id,
                name="__get_pending_inputs",
            )
            pending = query_resp.result
            if pending and pending.get("pending_inputs"):
                return "WAITING_FOR_INPUT"
        except Exception:
            pass

        time.sleep(4)


def get_pending_inputs(client: Mistral, execution_id: str):
    """Query the workflow for pending HITL inputs.

    Args:
        client: Mistral API client.
        execution_id: The paused workflow execution.

    Returns:
        List of pending input dicts, each with a "task_id" and "input_schema".
        Empty list if no inputs are pending.
    """
    query_resp = client.workflows.executions.query_workflow_execution(
        execution_id=execution_id,
        name="__get_pending_inputs",
    )
    pending = query_resp.result
    if pending and pending.get("pending_inputs"):
        return pending["pending_inputs"]
    return []


def submit_review(client: Mistral, execution_id: str, task_id: str, approved: bool, notes: str):
    """Submit clinician review to resume the paused workflow.

    Args:
        client: Mistral API client.
        execution_id: The paused workflow execution.
        task_id: The pending input task ID from get_pending_inputs.
        approved: Whether the clinician approved the concordance assessment.
        notes: Free-text clinician notes.
    """
    client.workflows.executions.update_workflow_execution(
        execution_id=execution_id,
        name="__submit_input",
        input={
            "task_id": task_id,
            "input": {"approved": approved, "notes": notes},
        },
    )


def get_result(client: Mistral, execution_id: str):
    """Fetch the final workflow result.

    Args:
        client: Mistral API client.
        execution_id: A completed workflow execution.

    Returns:
        The workflow result dict (matches WorkflowResult schema).
    """
    execution = client.workflows.executions.get_workflow_execution(
        execution_id=execution_id
    )
    return execution.result


# ---------------------------------------------------------------------------
# Streamlit UI layout
#
# The page has three sections:
#   1. Sidebar: clinical question input, jurisdiction selector, run button.
#   2. Main area (on run): triggers the workflow, shows live progress via
#      history-event polling, handles HITL review if concordance is not high.
#   3. Results display: concordance banner, per-jurisdiction tabs with
#      summaries and retrieved chunks, clinician review status.
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Clinical Guideline Navigator",
    layout="wide",
)

st.title("Clinical Guideline Navigator")
st.caption("Cross-jurisdictional clinical guideline analysis powered by Mistral Workflows")

# Sidebar: query input
with st.sidebar:
    st.header("Query")

    # In eval mode, show a dropdown of the 17 eval questions above the textarea.
    default_question = ""
    if EVAL_MODE:
        eval_questions = load_eval_questions()
        labels = [label for label, _ in eval_questions]
        selected_label = st.selectbox("Eval question", labels, index=None, placeholder="Select an eval question...")
        if selected_label:
            default_question = next(q for l, q in eval_questions if l == selected_label)

    question = st.text_area(
        "Clinical question",
        value=default_question,
        height=100,
    )
    condition = st.text_input("Condition", value="type-2-diabetes")
    selected = st.multiselect(
        "Jurisdictions",
        options=list(JURISDICTIONS.keys()),
        default=list(JURISDICTIONS.keys()),
        format_func=lambda x: JURISDICTIONS[x],
    )
    run_button = st.button("Run Analysis", type="primary", disabled=not question or not selected)

# Main area: trigger workflow, poll for progress, handle HITL or completion.
if run_button:
    client = get_client()

    with st.status("Running workflow...", expanded=True) as status_ui:
        st.write("Triggering workflow execution...")
        execution_id = trigger_workflow(client, question, condition, selected)
        st.write(f"Execution: `{execution_id[:16]}...`")

        final_status = poll_with_progress(client, execution_id, st, selected)

        if final_status == "COMPLETED":
            status_ui.update(label="Workflow completed", state="complete")
            st.session_state["result"] = get_result(client, execution_id)
            st.session_state["execution_id"] = execution_id
            st.session_state["waiting_for_review"] = False

        elif final_status == "WAITING_FOR_INPUT":
            status_ui.update(label="Waiting for clinician review", state="running")
            st.session_state["execution_id"] = execution_id
            st.session_state["pending_inputs"] = get_pending_inputs(client, execution_id)
            st.session_state["waiting_for_review"] = True

        elif final_status == "FAILED":
            status_ui.update(label="Workflow failed", state="error")
            st.error("Workflow execution failed. Check the Executions tab for details.")

# HITL review form: shown when concordance is partial or contradiction.
# The clinician approves or rejects; the decision is sent back to the
# paused workflow via update_workflow_execution.
if st.session_state.get("waiting_for_review"):
    st.warning("Concordance requires clinician review. Please review and submit.")

    with st.form("review_form"):
        approved = st.checkbox("Approve", value=True)
        notes = st.text_area("Clinician notes", placeholder="Optional comments...")
        submitted = st.form_submit_button("Submit Review")

    if submitted:
        client = get_client()
        task_id = st.session_state["pending_inputs"][0]["task_id"]
        submit_review(
            client,
            st.session_state["execution_id"],
            task_id,
            approved,
            notes,
        )
        with st.status("Waiting for workflow to complete...", expanded=True) as status_ui:
            final_status = poll_with_progress(client, st.session_state["execution_id"], st, selected)
            if final_status == "COMPLETED":
                st.session_state["result"] = get_result(client, st.session_state["execution_id"])
                st.session_state["waiting_for_review"] = False
                st.rerun()

# Results display: concordance banner, per-jurisdiction tabs, review status.
if st.session_state.get("result"):
    result = st.session_state["result"]

    # Concordance banner
    concordance = result.get("concordance", {})
    score = concordance.get("score", "unknown")
    color = CONCORDANCE_COLORS.get(score, "gray")
    st.markdown(f"### Concordance: :{color}[{score.upper()}]")
    st.markdown(f"*{concordance.get('reasoning', '')}*")

    # Agreements / differences
    col_agree, col_diff = st.columns(2)
    with col_agree:
        st.markdown("**Agreements**")
        for a in concordance.get("key_agreements", []):
            st.markdown(f"- {a}")
    with col_diff:
        st.markdown("**Differences**")
        for d in concordance.get("key_differences", []):
            st.markdown(f"- {d}")

    st.divider()

    # Per-jurisdiction results
    st.markdown("### Per-jurisdiction summaries")
    jurisdiction_results = result.get("jurisdiction_results", [])

    tabs = st.tabs([JURISDICTIONS.get(r["jurisdiction"], r["jurisdiction"]) for r in jurisdiction_results])
    for tab, jr in zip(tabs, jurisdiction_results):
        with tab:
            st.markdown(f"**Summary** ({jr['model_used']})")
            st.info(jr["summary"])

            with st.expander("Retrieved chunks"):
                for i, chunk in enumerate(jr["retrieved_chunks"], 1):
                    st.text(f"[{i}] {chunk}")

    # Review status
    st.divider()
    review_required = result.get("clinician_review_required", False)
    if review_required:
        approved = result.get("clinician_approved")
        notes = result.get("clinician_notes", "")
        status_text = "Approved" if approved else "Rejected"
        st.markdown(f"**Clinician review:** {status_text}")
        if notes:
            st.markdown(f"**Notes:** {notes}")
    else:
        st.markdown("**Clinician review:** Not required (high concordance)")

    # Execution telemetry: collapsed by default, shown after every completed run.
    if st.session_state.get("execution_id"):
        st.divider()
        render_telemetry(get_client(), st.session_state["execution_id"])
