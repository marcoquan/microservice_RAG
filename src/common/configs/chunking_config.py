from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ChunkingSettings(BaseSettings):
    max_chunk_size: int = Field(default=1000)
    chunk_overlap: int = Field(default=1)
    min_chunk_size: int = Field(default=200)

    model_config = SettingsConfigDict(
        env_prefix="CHUNKING_",
        case_sensitive=False,
        env_file="config.env",
        extra="ignore",
    )


settings = ChunkingSettings()
