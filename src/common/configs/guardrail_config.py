from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class GuardrailConfig(BaseSettings):
    enable: bool = False

    # Configurazione per caricare variabili d'ambiente
    model_config = SettingsConfigDict(
        env_prefix="GUARDRAIL_",
        case_sensitive=False
    )