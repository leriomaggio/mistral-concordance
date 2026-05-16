"""Tests for the execution telemetry module."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from clinical_demo.telemetry import (
    ActivityTrace,
    ExecutionTelemetry,
    _parse_timestamp,
    _render_activity_bar,
    fetch_execution_telemetry,
)


class TestActivityTrace:
    def test_duration_both_timestamps(self):
        t0 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        t1 = datetime(2026, 1, 1, 0, 0, 5, tzinfo=timezone.utc)
        a = ActivityTrace(name="test", scheduled_at=t0, completed_at=t1)
        assert a.duration_seconds == 5.0

    def test_duration_missing_completed(self):
        t0 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        a = ActivityTrace(name="test", scheduled_at=t0)
        assert a.duration_seconds is None

    def test_duration_zero(self):
        t0 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        a = ActivityTrace(name="test", scheduled_at=t0, completed_at=t0)
        assert a.duration_seconds == 0.0

    def test_failed_flag(self):
        a = ActivityTrace(name="test", failed=True)
        assert a.failed is True


class TestExecutionTelemetry:
    def test_counts(self):
        t = ExecutionTelemetry(
            execution_id="abc",
            activities=[
                ActivityTrace(name="a1"),
                ActivityTrace(name="a2", failed=True),
                ActivityTrace(name="a3"),
            ],
        )
        assert t.activity_count == 3
        assert t.error_count == 1

    def test_empty_activities(self):
        t = ExecutionTelemetry(execution_id="abc")
        assert t.activity_count == 0
        assert t.error_count == 0

    def test_duration_from_ms(self):
        t = ExecutionTelemetry(execution_id="abc", total_duration_ms=12300)
        assert t.total_duration_seconds == 12.3

    def test_duration_none(self):
        t = ExecutionTelemetry(execution_id="abc")
        assert t.total_duration_seconds is None

    def test_studio_url(self):
        t = ExecutionTelemetry(execution_id="test123")
        assert "executionId=test123" in t.studio_url
        assert "console.mistral.ai/build/workflows/" in t.studio_url
        assert "clinical-guideline-review" in t.studio_url


class TestParseTimestamp:
    def test_valid_utc(self):
        ts = _parse_timestamp("2026-05-14T15:10:35.811747Z")
        assert ts is not None
        assert ts.year == 2026

    def test_valid_offset(self):
        ts = _parse_timestamp("2026-05-14T15:10:35.811747+00:00")
        assert ts is not None

    def test_invalid(self):
        assert _parse_timestamp("not-a-timestamp") is None

    def test_empty(self):
        assert _parse_timestamp("") is None

    def test_none(self):
        assert _parse_timestamp(None) is None


class TestRenderActivityBar:
    def test_full_bar(self):
        bar = _render_activity_bar(10.0, 10.0, width=10)
        assert bar == "\u2588" * 10

    def test_half_bar(self):
        bar = _render_activity_bar(5.0, 10.0, width=10)
        assert bar.count("\u2588") == 5
        assert bar.count("\u2591") == 5

    def test_minimum_one_filled(self):
        bar = _render_activity_bar(0.01, 10.0, width=10)
        assert bar.count("\u2588") >= 1

    def test_zero_max_duration(self):
        bar = _render_activity_bar(5.0, 0.0, width=10)
        assert len(bar) == 10

    def test_single_activity(self):
        bar = _render_activity_bar(3.0, 3.0, width=20)
        assert bar == "\u2588" * 20


class TestFetchExecutionTelemetry:
    @patch("clinical_demo.telemetry._fetch_history_activities")
    def test_successful_fetch(self, mock_history):
        """Successful trace summary + activity history fetch."""
        mock_client = MagicMock()
        mock_summary = MagicMock()
        mock_summary.total_duration_ms = 5000
        mock_summary.status = "COMPLETED"
        mock_client.workflows.executions.get_workflow_execution_trace_summary.return_value = mock_summary

        t0 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        t1 = datetime(2026, 1, 1, 0, 0, 2, tzinfo=timezone.utc)
        mock_history.return_value = [
            ActivityTrace(name="retrieve", scheduled_at=t0, completed_at=t1),
        ]

        result = fetch_execution_telemetry(mock_client, "test-exec-id")

        assert result.total_duration_ms == 5000
        assert result.activity_count == 1
        assert result.activities[0].name == "retrieve"

    @patch("clinical_demo.telemetry._fetch_history_activities")
    def test_sdk_exception_fallback(self, mock_history):
        """SDK exception results in partial telemetry, not a crash."""
        mock_client = MagicMock()
        mock_client.workflows.executions.get_workflow_execution_trace_summary.side_effect = Exception("API error")
        mock_history.return_value = [ActivityTrace(name="a1")]

        result = fetch_execution_telemetry(mock_client, "test-exec-id")

        assert result.total_duration_ms is None
        assert result.activity_count == 1

    @patch("clinical_demo.telemetry._fetch_history_activities")
    def test_history_exception_fallback(self, mock_history):
        """History fetch exception results in empty activities."""
        mock_client = MagicMock()
        mock_summary = MagicMock()
        mock_summary.total_duration_ms = 3000
        mock_summary.status = "COMPLETED"
        mock_client.workflows.executions.get_workflow_execution_trace_summary.return_value = mock_summary
        mock_history.side_effect = Exception("Network error")

        result = fetch_execution_telemetry(mock_client, "test-exec-id")

        assert result.total_duration_ms == 3000
        assert result.activity_count == 0

    @patch("clinical_demo.telemetry._fetch_history_activities")
    def test_both_fail(self, mock_history):
        """Both SDK calls fail; telemetry is empty but not an error."""
        mock_client = MagicMock()
        mock_client.workflows.executions.get_workflow_execution_trace_summary.side_effect = Exception("fail")
        mock_history.side_effect = Exception("fail")

        result = fetch_execution_telemetry(mock_client, "bad-id")

        assert result.execution_id == "bad-id"
        assert result.total_duration_ms is None
        assert result.activity_count == 0
        assert result.error_count == 0

    @patch("clinical_demo.telemetry._fetch_history_activities")
    def test_errored_activity(self, mock_history):
        """Activity with failed=True is counted in error_count."""
        mock_client = MagicMock()
        mock_summary = MagicMock()
        mock_summary.total_duration_ms = 1000
        mock_summary.status = "FAILED"
        mock_client.workflows.executions.get_workflow_execution_trace_summary.return_value = mock_summary

        mock_history.return_value = [
            ActivityTrace(name="a1", failed=False),
            ActivityTrace(name="a2", failed=True),
        ]

        result = fetch_execution_telemetry(mock_client, "test-id")

        assert result.error_count == 1
        assert result.activity_count == 2
