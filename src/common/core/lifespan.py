from fastapi import FastAPI
from fastapi.concurrency import asynccontextmanager

from src.common.core import AppContext, resolve_dependencies
from src.common.loggers import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.debug("Loading application context")
    # 1. Il risolutore fa tutto il lavoro pesante
    instantiated_services = resolve_dependencies()
    # 2. Il contesto viene popolato
    app.state.app_context = AppContext(services=instantiated_services)
    logger.debug("Loaded application context")

    logger.debug("Running post_construct of services in AppContext...")
    await app.state.app_context.post_construct()
    logger.debug("Post-configuration services initialized.")

    yield

    logger.debug("Shutting down application")
    await app.state.app_context.shutdown()
    logger.debug("Application shutted down successfully")
