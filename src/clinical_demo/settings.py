import json
import os
from pathlib import Path

from pydantic import BaseModel


class JurisdictionConfig(BaseModel):
    """Library and agent IDs for a single jurisdiction."""

    library_id: str
    agent_id: str


class Settings(BaseModel):
    """Application-wide configuration, resolved from environment variables."""

    project_root: Path
    mistral_api_key: str
    mistral_model: str
    llm_temperature: float
    llm_random_seed: int
    jurisdictions: dict[str, JurisdictionConfig]

    model_config = {"arbitrary_types_allowed": True}

    @property
    def data_dir(self) -> Path:
        """Path to the data directory."""
        return self.project_root / "data"

    @property
    def eval_dir(self) -> Path:
        """Path to the eval directory."""
        return self.project_root / "eval"

    def get_jurisdiction(self, key: str) -> JurisdictionConfig:
        """Look up a jurisdiction's Library and agent config by key.

        Args:
            key: Jurisdiction identifier (e.g. "nice-uk", "has-france").

        Returns:
            JurisdictionConfig with library_id and agent_id.

        Raises:
            ValueError: If the key is not in the configured jurisdictions.
        """
        if key not in self.jurisdictions:
            raise ValueError(
                f"Unknown jurisdiction '{key}'. "
                f"Available: {list(self.jurisdictions.keys())}"
            )
        return self.jurisdictions[key]


def _find_project_root() -> Path:
    """Walk up from CWD or the package location to find pyproject.toml."""
    # Try PROJECT_ROOT env var first
    env_root = os.environ.get("PROJECT_ROOT")
    if env_root:
        return Path(env_root)
    # Walk up from CWD
    candidate = Path.cwd()
    for _ in range(10):
        if (candidate / "pyproject.toml").exists():
            return candidate
        candidate = candidate.parent
    raise RuntimeError("Could not find project root (no pyproject.toml found)")


def get_settings() -> Settings:
    """Build Settings from environment variables and .env file.

    Returns:
        Fully resolved Settings with project root, API key, model name,
        and per-jurisdiction Library/agent configuration.
    """
    raw = os.environ.get("JURISDICTIONS_CONFIG", "{}")
    jurisdictions = {
        k: JurisdictionConfig(**v) for k, v in json.loads(raw).items()
    }
    return Settings(
        project_root=_find_project_root(),
        mistral_api_key=os.environ["MISTRAL_API_KEY"],
        mistral_model=os.environ.get("MISTRAL_MODEL", "mistral-medium-latest"),
        llm_temperature=float(os.environ.get("LLM_TEMPERATURE", "0.0")),
        llm_random_seed=int(os.environ.get("LLM_RANDOM_SEED", "42")),
        jurisdictions=jurisdictions,
    )
