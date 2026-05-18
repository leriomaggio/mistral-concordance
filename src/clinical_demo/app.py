"""Streamlit UI for the clinical guideline navigator.

Two modes:
    Demo: free-form clinical question input.
    Eval: select from the 17 evaluation questions, compare against ground truth.

Run with: uv run streamlit run src/clinical_demo/app.py
"""

import os
import time
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv
from mistralai.client import Mistral

from clinical_demo.components import (
    compute_eval_comparison,
    render_concordance_banner,
    render_dimension_breakdown,
    render_eval_comparison,
)
from clinical_demo.telemetry import render_telemetry

load_dotenv(override=True)

WORKFLOW_NAME = "clinical-guideline-review"
DEPLOYMENT_NAME = os.environ.get("DEPLOYMENT_NAME", "clinical-guideline-demo")

JURISDICTIONS = {
    "nice-uk": "NICE (UK)",
    "has-france": "HAS (France)",
    "iqwig-germany": "IQWiG/G-BA (Germany)",
}

# Jurisdiction key mapping: eval YAML uses NICE/HAS/IQWIG; workflow uses nice-uk/has-france/iqwig-germany
EVAL_TO_WORKFLOW_JUR = {
    "NICE": "nice-uk",
    "HAS": "has-france",
    "IQWIG": "iqwig-germany",
}


@st.cache_data
def load_eval_question_set():
    """Load the v2 evaluation question set. Cached across reruns.

    Returns:
        List of EvalQuestion objects from the v2 ground truth.
    """
    from clinical_demo.eval.loader import load_question_set
    from clinical_demo.settings import _find_project_root

    eval_dir = _find_project_root() / "eval"
    qs = load_question_set(eval_dir, version="v2")
    return qs.questions


def get_client() -> Mistral:
    """Create a Mistral API client from the environment."""
    return Mistral(api_key=os.environ["MISTRAL_API_KEY"])


def trigger_workflow(
    client: Mistral,
    question: str,
    condition: str,
    jurisdictions: list[str],
    eval_mode: bool = False,
) -> str:
    """Start a workflow execution and return the execution ID.

    Args:
        client: Mistral API client.
        question: Free-text clinical question.
        condition: Clinical condition identifier (e.g. "type-2-diabetes").
        jurisdictions: List of jurisdiction keys to query.
        eval_mode: If True, the workflow auto-approves HITL pauses.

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
            "eval_mode": eval_mode,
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


def poll_with_progress(
    client: Mistral, execution_id: str, status_container, jurisdictions: list[str]
):
    """Poll execution status and show high-level progress per jurisdiction.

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
    scheduled_activities: dict[str, str] = {}
    retrieve_count = 0
    shown_messages: set[str] = set()

    def show(msg: str):
        """Write a progress message, deduplicating repeats."""
        if msg not in shown_messages:
            shown_messages.add(msg)
            status_container.write(msg)

    while True:
        execution = client.workflows.executions.get_workflow_execution(
            execution_id=execution_id
        )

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


def get_result(client: Mistral, execution_id: str):
    """Fetch the final workflow result."""
    execution = client.workflows.executions.get_workflow_execution(
        execution_id=execution_id
    )
    return execution.result


def run_workflow_and_display(
    question: str, jurisdictions: list[str], eval_mode: bool = False
):
    """Execute the workflow, display progress, and store the result in session state.

    Args:
        question: The clinical question text.
        jurisdictions: Workflow jurisdiction keys.
        eval_mode: If True, the workflow auto-approves HITL pauses.
    """
    client = get_client()

    with st.status("Running workflow...", expanded=True) as status_ui:
        st.write("Triggering workflow execution...")
        execution_id = trigger_workflow(
            client, question, "type-2-diabetes", jurisdictions, eval_mode=eval_mode
        )
        st.write(f"Execution: `{execution_id[:16]}...`")

        final_status = poll_with_progress(client, execution_id, st, jurisdictions)

        if final_status == "COMPLETED":
            status_ui.update(label="Workflow completed", state="complete")
            st.session_state["result"] = get_result(client, execution_id)
            st.session_state["execution_id"] = execution_id
            st.session_state["waiting_for_review"] = False

        elif final_status == "WAITING_FOR_INPUT":
            status_ui.update(label="Waiting for clinician review", state="running")
            st.session_state["execution_id"] = execution_id
            query_resp = client.workflows.executions.query_workflow_execution(
                execution_id=execution_id, name="__get_pending_inputs"
            )
            st.session_state["pending_inputs"] = query_resp.result.get(
                "pending_inputs", []
            )
            st.session_state["waiting_for_review"] = True

        elif final_status == "FAILED":
            status_ui.update(label="Workflow failed", state="error")
            st.error("Workflow execution failed. Check the Executions tab for details.")


def render_results(result: dict):
    """Render the workflow results: concordance, per-jurisdiction summaries, dimensions.

    Args:
        result: The workflow result dict.
    """
    concordance = result.get("concordance", {})

    # Concordance banner + dimension breakdown (expanded by default)
    render_concordance_banner(concordance)
    render_dimension_breakdown(concordance, expanded=True)

    st.divider()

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

    tabs = st.tabs(
        [
            JURISDICTIONS.get(r["jurisdiction"], r["jurisdiction"])
            for r in jurisdiction_results
        ]
    )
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


# ---------------------------------------------------------------------------
# Streamlit page config and layout
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Clinical Guideline Navigator", layout="wide")
st.title("Clinical Guideline Navigator")
st.caption(
    "Cross-jurisdictional clinical guideline analysis powered by Mistral Workflows"
)

# Mode selector in sidebar
with st.sidebar:
    mode = st.radio("Mode", ["Demo", "Eval"], horizontal=True)
    st.divider()

# ---------------------------------------------------------------------------
# DEMO MODE
# ---------------------------------------------------------------------------
if mode == "Demo":
    with st.sidebar:
        st.header("Query")
        question = st.text_area(
            "Clinical question",
            value="",
            height=100,
            placeholder="Enter a clinical question...",
        )
        condition = st.text_input("Condition", value="type-2-diabetes")
        selected = st.multiselect(
            "Jurisdictions",
            options=list(JURISDICTIONS.keys()),
            default=list(JURISDICTIONS.keys()),
            format_func=lambda x: JURISDICTIONS[x],
        )
        run_button = st.button(
            "Run Analysis", type="primary", disabled=not question or not selected
        )

    if run_button:
        run_workflow_and_display(question, selected)
        if st.session_state.get("result"):
            st.rerun()

    # HITL review form
    if st.session_state.get("waiting_for_review"):
        st.warning("Concordance requires clinician review. Please review and submit.")
        with st.form("review_form"):
            approved = st.checkbox("Approve", value=True)
            notes = st.text_area("Clinician notes", placeholder="Optional comments...")
            submitted = st.form_submit_button("Submit Review")

        if submitted:
            client = get_client()
            task_id = st.session_state["pending_inputs"][0]["task_id"]
            client.workflows.executions.update_workflow_execution(
                execution_id=st.session_state["execution_id"],
                name="__submit_input",
                input={
                    "task_id": task_id,
                    "input": {"approved": approved, "notes": notes},
                },
            )
            with st.status("Waiting for workflow to complete...", expanded=True):
                final_status = poll_with_progress(
                    client,
                    st.session_state["execution_id"],
                    st,
                    list(JURISDICTIONS.keys()),
                )
                if final_status == "COMPLETED":
                    st.session_state["result"] = get_result(
                        client, st.session_state["execution_id"]
                    )
                    st.session_state["waiting_for_review"] = False
                    st.rerun()

    # Results display
    if st.session_state.get("result"):
        render_results(st.session_state["result"])
        if st.session_state.get("execution_id"):
            st.divider()
            render_telemetry(get_client(), st.session_state["execution_id"])

# ---------------------------------------------------------------------------
# EVAL MODE
# ---------------------------------------------------------------------------
elif mode == "Eval":
    eval_questions = load_eval_question_set()

    with st.sidebar:
        st.header("Evaluation")
        # Question selector
        question_labels = [
            (
                f"{q.id.split('_')[0]}: {q.question[:60]}..."
                if len(q.question) > 60
                else f"{q.id.split('_')[0]}: {q.question}"
            )
            for q in eval_questions
        ]
        selected_idx = st.selectbox(
            "Select question",
            range(len(eval_questions)),
            format_func=lambda i: question_labels[i],
            index=None,
            placeholder="Choose an eval question...",
        )

    if selected_idx is not None:
        eq = eval_questions[selected_idx]

        # Question details panel
        st.markdown(f"### {eq.id}")
        st.markdown(f"**{eq.question}**")

        col_meta1, col_meta2, col_meta3 = st.columns(3)
        with col_meta1:
            st.metric("Difficulty", eq.difficulty)
        with col_meta2:
            st.metric("Expected concordance", eq.expected_concordance)
        with col_meta3:
            st.metric("Jurisdictions", ", ".join(eq.jurisdictions))

        if eq.consistency_flag:
            st.info(
                f"This question has a consistency_flag (v1 label: {eq.consistency_flag.existing_label}, "
                f"rule-derived: {eq.consistency_flag.rule_derived_label}). "
                f"See eval/eval_questions_t2dm_v2.yaml for adjudication notes."
            )

        # Run button
        workflow_jurs = [EVAL_TO_WORKFLOW_JUR[j] for j in eq.jurisdictions]
        run_eval = st.button("Run", type="primary")

        if run_eval:
            run_workflow_and_display(eq.question, workflow_jurs, eval_mode=True)
            if st.session_state.get("result"):
                st.rerun()

        # Results + comparison
        if st.session_state.get("result"):
            result = st.session_state["result"]
            render_results(result)

            # Eval comparison block
            concordance = result.get("concordance", {})
            system_dims = concordance.get("dimensions", {})
            system_score = concordance.get("score", "unknown")

            if eq.expected_concordance == "not_applicable":
                st.divider()
                st.caption(
                    "Sub-pan-jurisdictional question. Concordance scoring does not apply."
                )
            elif eq.has_dimensions:
                comparison = compute_eval_comparison(
                    system_dimensions=system_dims,
                    expected_dimensions=eq.expected_dimensions,
                    system_score=system_score,
                    expected_concordance=eq.expected_concordance,
                )
                st.divider()
                render_eval_comparison(comparison)

            # Telemetry
            if st.session_state.get("execution_id"):
                st.divider()
                render_telemetry(get_client(), st.session_state["execution_id"])
    else:
        st.info("Select an evaluation question from the sidebar to begin.")
