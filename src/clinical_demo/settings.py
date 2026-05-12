import json
import os

from pydantic import BaseModel


class JurisdictionConfig(BaseModel):
    library_id: str
    agent_id: str


class Settings(BaseModel):
    mistral_api_key: str
    jurisdictions: dict[str, JurisdictionConfig]

    def get_jurisdiction(self, key: str) -> JurisdictionConfig:
        if key not in self.jurisdictions:
            raise ValueError(
                f"Unknown jurisdiction '{key}'. "
                f"Available: {list(self.jurisdictions.keys())}"
            )
        return self.jurisdictions[key]


def get_settings() -> Settings:
    # JURISDICTIONS_CONFIG is a JSON string: {"nice-uk": {"library_id": "...", "agent_id": "..."}, ...}
    raw = os.environ.get("JURISDICTIONS_CONFIG", "{}")
    jurisdictions = {
        k: JurisdictionConfig(**v) for k, v in json.loads(raw).items()
    }
    return Settings(
        mistral_api_key=os.environ["MISTRAL_API_KEY"],
        jurisdictions=jurisdictions,
    )
