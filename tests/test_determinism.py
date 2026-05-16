"""Tests verifying determinism parameters are passed to all LLM call sites.

The activity functions are wrapped by the Temporal SDK, so direct invocation
with explicit settings is not possible. These tests verify the parameter
configuration at the settings and SDK integration level instead.
"""

from pathlib import Path
from unittest.mock import patch

from clinical_demo.settings import Settings, JurisdictionConfig


def _make_settings(**overrides) -> Settings:
    """Create a test Settings instance with sensible defaults."""
    defaults = dict(
        project_root=Path("."),
        mistral_api_key="fake",
        mistral_model="test-model",
        llm_temperature=0.0,
        llm_random_seed=42,
        jurisdictions={
            "nice-uk": JurisdictionConfig(library_id="lib1", agent_id="ag1"),
        },
    )
    defaults.update(overrides)
    return Settings(**defaults)


class TestSettingsDefaults:
    """Verify the default temperature and seed values."""

    @patch.dict("os.environ", {"MISTRAL_API_KEY": "fake", "PROJECT_ROOT": "."}, clear=False)
    def test_default_temperature(self):
        from clinical_demo.settings import get_settings
        s = get_settings()
        assert s.llm_temperature == 0.0

    @patch.dict("os.environ", {"MISTRAL_API_KEY": "fake", "PROJECT_ROOT": "."}, clear=False)
    def test_default_seed(self):
        from clinical_demo.settings import get_settings
        s = get_settings()
        assert s.llm_random_seed == 42

    @patch.dict("os.environ", {
        "MISTRAL_API_KEY": "fake",
        "PROJECT_ROOT": ".",
        "LLM_TEMPERATURE": "0.01",
        "LLM_RANDOM_SEED": "123",
    }, clear=False)
    def test_custom_values(self):
        from clinical_demo.settings import get_settings
        s = get_settings()
        assert s.llm_temperature == 0.01
        assert s.llm_random_seed == 123


class TestSettingsOnActivities:
    """Verify that Settings carries the temperature and seed to activity code."""

    def test_settings_has_temperature(self):
        s = _make_settings()
        assert s.llm_temperature == 0.0

    def test_settings_has_seed(self):
        s = _make_settings()
        assert s.llm_random_seed == 42

    def test_custom_temperature_propagates(self):
        s = _make_settings(llm_temperature=0.01)
        assert s.llm_temperature == 0.01

    def test_custom_seed_propagates(self):
        s = _make_settings(llm_random_seed=99)
        assert s.llm_random_seed == 99


class TestCompletionArgsConstruction:
    """Verify that CompletionArgs can be constructed from settings values."""

    def test_completion_args_from_settings(self):
        from mistralai.client.models.completionargs import CompletionArgs
        s = _make_settings()
        args = CompletionArgs(
            temperature=s.llm_temperature,
            random_seed=s.llm_random_seed,
        )
        assert args.temperature == 0.0
        assert args.random_seed == 42


class TestActivitySourceVerification:
    """Verify that the activity source code references settings for LLM params.

    These tests inspect the source to confirm temperature and seed are not
    hardcoded but come from settings.
    """

    def test_assess_concordance_uses_settings_temperature(self):
        import inspect
        from clinical_demo.activities import assess_concordance
        src = inspect.getsource(assess_concordance)
        assert "settings.llm_temperature" in src
        assert "settings.llm_random_seed" in src

    def test_retrieve_uses_completion_args(self):
        import inspect
        from clinical_demo.activities import retrieve_from_library
        src = inspect.getsource(retrieve_from_library)
        assert "CompletionArgs" in src
        assert "settings.llm_temperature" in src
        assert "settings.llm_random_seed" in src

    def test_generate_locally_uses_settings(self):
        import inspect
        from clinical_demo.activities import generate_locally
        src = inspect.getsource(generate_locally)
        assert "settings.llm_temperature" in src
        assert "settings.llm_random_seed" in src
        assert "mx.random.seed" in src
