from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class GunicornSettings(BaseSettings):
    # Mapping diretto delle opzioni Gunicorn
    # Usiamo Field con alias se necessario, ma di base i nomi coincidono

    bind: str = Field(default="0.0.0.0:8002")
    workers: int = Field(default=1, ge=1)
    worker_class: str = Field(default="uvicorn.workers.UvicornWorker")

    # Logging
    accesslog: str = Field(default="-")
    errorlog: str = Field(default="-")
    loglevel: str = Field(default="info")

    # Timeout
    timeout: int = Field(default=120)

    # Riavvio automatico
    max_requests: int = Field(default=0)  # 0 = nessun riciclo (ricaricherebbe il modello)
    max_requests_jitter: int = Field(default=50)

    # Configurazione per caricare variabili d'ambiente
    model_config = SettingsConfigDict(
        env_prefix="GUNICORN_",
        case_sensitive=False
    )

settings = GunicornSettings()
globals().update(settings.model_dump())