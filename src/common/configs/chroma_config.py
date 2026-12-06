from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ChromaSettings(BaseSettings):
    host: str = Field(default="localhost")
    port: int = Field(default=8100)
    collection_name: str = Field(default="rag_documents")

    model_config = SettingsConfigDict(env_prefix="CHROMA_", case_sensitive=False)


settings = ChromaSettings()
