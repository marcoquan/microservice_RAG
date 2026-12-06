from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AnthropicSettings(BaseSettings):
    api_key: str = Field(default="")
    model: str = Field(default="claude-opus-4-8")
    max_tokens: int = Field(default=1024)

    model_config = SettingsConfigDict(env_prefix="ANTHROPIC_", case_sensitive=False)


settings = AnthropicSettings()
