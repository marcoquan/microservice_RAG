from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisConfig(BaseSettings):
    host: str = Field(default="localhost")
    port: int = Field(default=6379)
    db: int = Field(default=0)
    cache_enable: bool = Field(default=True)
    score_threshold: float = Field(default=0.01)
    ttl: int | None = Field(default=None)

    model_config = SettingsConfigDict(env_prefix="REDIS_", case_sensitive=False)

    @property
    def redis_url(self) -> str:
        return f"redis://{self.host}:{self.port}/{self.db}"


settings = RedisConfig()
