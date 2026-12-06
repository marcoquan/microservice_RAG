from src.core.models.query_model import QueryModel
from src.core.requests.query_request import QueryRequest
from src.core.responses.query_response import QueryResponse


class QueryMapper:

    @staticmethod
    def from_request_to_model(req: QueryRequest) -> QueryModel:
        return QueryModel(question=req.question)

    @staticmethod
    def from_model_to_response(model: QueryModel) -> QueryResponse:
        return QueryResponse(answer=model.answer or "", sources=model.sources)
