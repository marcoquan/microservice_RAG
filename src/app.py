from fastapi import FastAPI
from src.common.core import lifespan
from src.common.routers.health_router import health_router
from src.core.routers import __all__ as core_routers
import src.core.repositories  # noqa: F401 — triggers @service registration
import src.common.embeddings  # noqa: F401 — triggers @service registration
import src.common.agents  # noqa: F401 — triggers @service registration

app = FastAPI(lifespan=lifespan)

app.include_router(health_router)
for router in core_routers:
    app.include_router(router)
