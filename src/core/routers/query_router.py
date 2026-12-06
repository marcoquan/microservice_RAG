from typing import Annotated

from fastapi import APIRouter, Depends

from src.common.core import provider_for
from src.core.mappers.query_mapper import QueryMapper
from src.core.requests.query_request import QueryRequest
from src.core.responses.query_response import QueryResponse
from src.core.services.query_service import QueryService

query_router = APIRouter(prefix="/query")


@query_router.post("", response_model=QueryResponse)
async def query_documents(
    query_service: Annotated[QueryService, Depends(provider_for(QueryService))],
    request: QueryRequest,
) -> QueryResponse:
    model = QueryMapper.from_request_to_model(request)
    model = await query_service.answer(model, top_k=request.top_k)
    return QueryMapper.from_model_to_response(model)
