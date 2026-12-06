from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class NewSessionMessageConfig(BaseSettings):

    model_config = SettingsConfigDict(
        env_prefix="NEW_SESSION_",
        env_file="config.env",
        extra="ignore",
    )

    mock: bool = Field(default=False)
    time: int = Field(default=120)