from pydantic import BaseModel, Field

from src.common.enums import HealthStatusEnum


class HealthResponse(BaseModel):
    status: HealthStatusEnum = Field(
        default=HealthStatusEnum.PASS, description="The status of the service"
    )
