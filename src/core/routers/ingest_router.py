from typing import Annotated

from fastapi import APIRouter, Depends

from src.common.core import provider_for
from src.core.mappers.ingest_mapper import IngestMapper
from src.core.requests.ingest_request import IngestRequest
from src.core.responses.ingest_response import IngestResponse
from src.core.services.ingest_service import IngestService

ingest_router = APIRouter(prefix="/ingest")


@ingest_router.post("", response_model=IngestResponse)
async def ingest_document(
    ingest_service: Annotated[IngestService, Depends(provider_for(IngestService))],
    request: IngestRequest,
) -> IngestResponse:
    document = IngestMapper.from_request_to_entity(request)
    result = await ingest_service.ingest(document)
    return IngestMapper.from_result_to_response(result)
