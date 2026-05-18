"""Workflow execution telemetry for the Streamlit UI.

Fetches execution trace data from the Mistral API and renders an
expandable telemetry section showing duration, activity count, error
count, and a per-activity timeline.

The trace summary comes from the SDK's get_workflow_execution_trace_summary.
The activity timeline comes from the Temporal history endpoint, which
provides per-activity scheduled/completed/failed events with timestamps.

For external observability backends (Jaeger, Grafana Tempo), the raw
OpenTelemetry trace data is available via:
    client.workflows.executions.get_workflow_execution_trace_otel(execution_id)
This is not surfaced in the UI but is the export path for production
observability pipelines.
"""

import os
import time
from dataclasses import dataclass, field
from datetime import datetime

import httpx
import streamlit as st
from mistralai.client import Mistral

STUDIO_EXECUTION_URL = (
    "https://console.mistral.ai/build/workflows/{workflow_name}"
    "?executionId={execution_id}"
)
WORKFLOW_NAME = "clinical-guideline-review"

MAX_FETCH_ATTEMPTS = 2
FETCH_RETRY_DELAY = 0.5


@dataclass
class ActivityTrace:
    """A single activity's execution trace."""

    name: str
    scheduled_at: datetime | None = None
    completed_at: datetime | None = None
    failed: bool = False

    @property
    def duration_seconds(self) -> float | None:
        """Compute activity duration in seconds, or None if incomplete.

        Returns:
            Duration in seconds, or None if the activity has not completed.
        """
        if self.scheduled_at and self.completed_at:
            return (self.completed_at - self.scheduled_at).total_seconds()
        return None


@dataclass
class ExecutionTelemetry:
    """Aggregated telemetry for a workflow execution."""

    execution_id: str
    total_duration_ms: int | None = None
    status: str = ""
    activities: list[ActivityTrace] = field(default_factory=list)

    @property
    def activity_count(self) -> int:
        """Total number of non-internal activities."""
        return len(self.activities)

    @property
    def error_count(self) -> int:
        """Number of activities that failed."""
        return sum(1 for a in self.activities if a.failed)

    @property
    def total_duration_seconds(self) -> float | None:
        """Total execution duration in seconds.

        Returns:
            Duration in seconds, or None if not available.
        """
        if self.total_duration_ms is not None:
            return self.total_duration_ms / 1000.0
        return None

    @property
    def studio_url(self) -> str:
        """URL to view this execution in Mistral AI Studio."""
        return STUDIO_EXECUTION_URL.format(
            workflow_name=WORKFLOW_NAME,
            execution_id=self.execution_id,
        )


def _parse_timestamp(ts: str) -> datetime | None:
    """Parse an ISO 8601 timestamp from the Temporal history.

    Args:
        ts: ISO 8601 timestamp string (e.g. "2026-05-14T15:10:35.811747Z").

    Returns:
        Parsed datetime, or None if parsing fails.
    """
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def _fetch_history_activities(execution_id: str) -> list[ActivityTrace]:
    """Extract per-activity traces from the Temporal execution history.

    Fetches the raw history via the REST API and correlates SCHEDULED,
    COMPLETED, and FAILED events by their event IDs.

    Args:
        execution_id: The workflow execution to fetch history for.

    Returns:
        List of ActivityTrace in execution order, excluding internal
        framework activities (those starting with "__").
    """
    resp = httpx.get(
        f"https://api.mistral.ai/v1/workflows/executions/{execution_id}/history",
        headers={"Authorization": f"Bearer {os.environ['MISTRAL_API_KEY']}"},
        timeout=15,
    )
    if resp.status_code != 200:
        return []

    events = resp.json().get("events", [])
    scheduled: dict[str, ActivityTrace] = {}

    for e in events:
        et = e.get("eventType", "")
        eid = e.get("eventId", "")

        if et == "EVENT_TYPE_ACTIVITY_TASK_SCHEDULED":
            attrs = e.get("activityTaskScheduledEventAttributes", {})
            name = attrs.get("activityType", {}).get("name", "")
            if name.startswith("__"):
                continue
            scheduled[eid] = ActivityTrace(
                name=name,
                scheduled_at=_parse_timestamp(e.get("eventTime", "")),
            )

        elif et == "EVENT_TYPE_ACTIVITY_TASK_STARTED":
            attrs = e.get("activityTaskStartedEventAttributes", {})
            sched_id = str(attrs.get("scheduledEventId", ""))
            # Started events refine the start time (scheduled is when queued,
            # started is when the worker picks it up). Use started if available.
            if sched_id in scheduled:
                started_at = _parse_timestamp(e.get("eventTime", ""))
                if started_at:
                    scheduled[sched_id].scheduled_at = started_at

        elif et == "EVENT_TYPE_ACTIVITY_TASK_COMPLETED":
            attrs = e.get("activityTaskCompletedEventAttributes", {})
            sched_id = str(attrs.get("scheduledEventId", ""))
            if sched_id in scheduled:
                scheduled[sched_id].completed_at = _parse_timestamp(
                    e.get("eventTime", "")
                )

        elif et == "EVENT_TYPE_ACTIVITY_TASK_FAILED":
            attrs = e.get("activityTaskFailedEventAttributes", {})
            sched_id = str(attrs.get("scheduledEventId", ""))
            if sched_id in scheduled:
                scheduled[sched_id].failed = True
                scheduled[sched_id].completed_at = _parse_timestamp(
                    e.get("eventTime", "")
                )

    return list(scheduled.values())


def fetch_execution_telemetry(client: Mistral, execution_id: str) -> ExecutionTelemetry:
    """Fetch telemetry for a completed workflow execution.

    Combines the SDK trace summary (for total duration and status) with
    the Temporal history (for per-activity timeline). Retries up to
    MAX_FETCH_ATTEMPTS times with FETCH_RETRY_DELAY between attempts.

    Args:
        client: Mistral API client.
        execution_id: The workflow execution to fetch telemetry for.

    Returns:
        ExecutionTelemetry with summary and activity timeline. Fields may
        be partially populated if some API calls fail.
    """
    telemetry = ExecutionTelemetry(execution_id=execution_id)

    for attempt in range(MAX_FETCH_ATTEMPTS):
        try:
            summary = client.workflows.executions.get_workflow_execution_trace_summary(
                execution_id=execution_id
            )
            telemetry.total_duration_ms = summary.total_duration_ms
            telemetry.status = summary.status or ""
            break
        except Exception:
            if attempt < MAX_FETCH_ATTEMPTS - 1:
                time.sleep(FETCH_RETRY_DELAY)

    for attempt in range(MAX_FETCH_ATTEMPTS):
        try:
            telemetry.activities = _fetch_history_activities(execution_id)
            break
        except Exception:
            if attempt < MAX_FETCH_ATTEMPTS - 1:
                time.sleep(FETCH_RETRY_DELAY)

    return telemetry


def _render_activity_bar(duration: float, max_duration: float, width: int = 20) -> str:
    """Render a proportional bar using Unicode block characters.

    Args:
        duration: This activity's duration in seconds.
        max_duration: The longest activity's duration (for scaling).
        width: Total bar width in characters.

    Returns:
        String of filled and empty block characters.
    """
    if max_duration <= 0:
        return "\u2591" * width
    filled = int(round((duration / max_duration) * width))
    filled = max(1, min(filled, width))
    return "\u2588" * filled + "\u2591" * (width - filled)


def render_telemetry(client: Mistral, execution_id: str) -> None:
    """Render the execution telemetry section in the Streamlit UI.

    Adds a collapsed expander below the results with execution ID,
    duration, activity count, error count, a Studio link, and a
    per-activity timeline with proportional duration bars.

    Falls back to a minimal message with the Studio link if the
    telemetry fetch fails. Never raises exceptions.

    Args:
        client: Mistral API client.
        execution_id: The workflow execution to display telemetry for.
    """
    studio_url = STUDIO_EXECUTION_URL.format(
        workflow_name=WORKFLOW_NAME,
        execution_id=execution_id,
    )

    try:
        telemetry = fetch_execution_telemetry(client, execution_id)
    except Exception:
        with st.expander("Execution telemetry"):
            st.markdown(f"Telemetry not yet available. [View in Studio]({studio_url})")
        return

    truncated_id = f"{execution_id[:6]}...{execution_id[-4:]}"

    with st.expander("Execution telemetry"):
        # Header row
        col_id, col_link = st.columns([3, 1])
        with col_id:
            st.markdown(f"**Execution:** `{truncated_id}`")
        with col_link:
            st.markdown(f"[View in Studio]({studio_url})")

        # Summary row
        duration_str = (
            f"{telemetry.total_duration_seconds:.1f}s"
            if telemetry.total_duration_seconds is not None
            else "n/a"
        )
        col_dur, col_act, col_err = st.columns(3)
        with col_dur:
            st.metric("Duration", duration_str)
        with col_act:
            st.metric("Activities", telemetry.activity_count)
        with col_err:
            st.metric("Errors", telemetry.error_count)

        # Activity timeline
        if telemetry.activities:
            st.markdown("**Timeline**")
            max_dur = max(
                (a.duration_seconds or 0.0 for a in telemetry.activities),
                default=0.0,
            )
            for activity in telemetry.activities:
                dur = activity.duration_seconds
                if dur is not None:
                    bar = _render_activity_bar(dur, max_dur)
                    status = " :red[FAILED]" if activity.failed else ""
                    st.text(f"  {activity.name:<35s} {dur:>5.1f}s  {bar}{status}")
                else:
                    st.text(f"  {activity.name:<35s}   n/a")
        elif not telemetry.activities and telemetry.total_duration_ms is not None:
            st.caption("Activity timeline not available.")
        else:
            st.markdown(f"Telemetry not yet available. [View in Studio]({studio_url})")
