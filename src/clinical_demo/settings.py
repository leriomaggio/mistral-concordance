import json
import os
from pathlib import Path

from pydantic import BaseModel


class JurisdictionConfig(BaseModel):
    library_id: str
    agent_id: str


class Settings(BaseModel):
    project_root: Path
    mistral_api_key: str
    mistral_model: str
    jurisdictions: dict[str, JurisdictionConfig]

    model_config = {"arbitrary_types_allowed": True}

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def eval_dir(self) -> Path:
        return self.project_root / "eval"

    def get_jurisdiction(self, key: str) -> JurisdictionConfig:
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
    raw = os.environ.get("JURISDICTIONS_CONFIG", "{}")
    jurisdictions = {
        k: JurisdictionConfig(**v) for k, v in json.loads(raw).items()
    }
    return Settings(
        project_root=_find_project_root(),
        mistral_api_key=os.environ["MISTRAL_API_KEY"],
        mistral_model=os.environ.get("MISTRAL_MODEL", "mistral-medium-latest"),
        jurisdictions=jurisdictions,
    )
