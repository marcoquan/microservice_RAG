from fastapi import APIRouter
from logging import getLogger

from src.common.responses import HealthResponse

logger = getLogger(__name__)


health_router = APIRouter(prefix="/health")

@health_router.get("", response_model=HealthResponse)
async def is_healthy():
    return HealthResponse()