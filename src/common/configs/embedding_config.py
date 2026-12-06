from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class EmbeddingSettings(BaseSettings):
    model: str = Field(default="BAAI/bge-m3")
    device: Literal["auto", "cpu", "mps", "cuda"] = Field(default="auto")
    batch_size: int = Field(default=8, ge=1)

    model_config = SettingsConfigDict(env_prefix="EMBEDDING_", case_sensitive=False, env_file="config.env", extra="ignore")

    @field_validator("model")
    @classmethod
    def _strip_model(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("EMBEDDING_MODEL non può essere vuoto")
        return value


settings = EmbeddingSettings()
