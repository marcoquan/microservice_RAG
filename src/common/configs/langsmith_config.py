from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LangSmithConfig(BaseSettings):
    tracing_v2: bool = Field(default=False)
    project: str = Field(default="rag-dslp")
    run_name: str = Field(default="query-rag")
    tags: list[str] = Field(default_factory=lambda: ["query", "rag"])

    model_config = SettingsConfigDict(env_prefix="LANGCHAIN_", case_sensitive=False)


settings = LangSmithConfig()
