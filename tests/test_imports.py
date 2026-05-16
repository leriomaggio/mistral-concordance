"""Verify that all application modules import cleanly."""


def test_import_models():
    from clinical_demo.models import (
        ClinicalQuery,
        ConcordanceAssessment,
        JurisdictionResult,
        LocalGenerationResult,
        RetrievedContext,
        WorkflowResult,
    )
    assert ClinicalQuery is not None
    assert WorkflowResult is not None


def test_import_settings():
    from clinical_demo.settings import Settings, JurisdictionConfig, get_settings
    assert Settings is not None
    assert JurisdictionConfig is not None


def test_import_eval_loader():
    from clinical_demo.eval.loader import (
        Citation,
        EvalQuestion,
        EvalQuestionSet,
        ExpectedKeyPoint,
        load_question_set,
    )
    assert load_question_set is not None


def test_import_eval_metrics():
    from clinical_demo.eval.metrics import (
        compute_retrieval_recall,
        compute_citation_faithfulness,
        compute_concordance_accuracy,
    )
    assert compute_retrieval_recall is not None


def test_import_eval_report():
    from clinical_demo.eval.report import generate_report
    assert generate_report is not None


def test_import_activities():
    from clinical_demo.activities import (
        retrieve_from_library,
        generate_locally,
        assess_concordance,
    )
    assert retrieve_from_library is not None


def test_import_app():
    from clinical_demo.app import (
        get_client,
        trigger_workflow,
        poll_with_progress,
        get_result,
        load_eval_question_set,
    )
    assert trigger_workflow is not None


def test_import_components():
    from clinical_demo.components import (
        compute_eval_comparison,
        render_concordance_banner,
        render_dimension_breakdown,
        render_eval_comparison,
    )
    assert compute_eval_comparison is not None


def test_import_telemetry():
    from clinical_demo.telemetry import (
        ActivityTrace,
        ExecutionTelemetry,
        fetch_execution_telemetry,
        render_telemetry,
    )
    assert fetch_execution_telemetry is not None
