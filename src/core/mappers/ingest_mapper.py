from src.core.entities.document import Document
from src.core.models.ingest_result import IngestResult
from src.core.requests.ingest_request import IngestRequest
from src.core.responses.ingest_response import IngestedDocumentResponse, IngestResponse


class IngestMapper:

    @staticmethod
    def from_request_to_entity(req: IngestRequest) -> Document:
        return Document(id="", source_path=req.file_path, content="")

    @staticmethod
    def from_result_to_response(result: IngestResult) -> IngestResponse:
        return IngestResponse(
            status="ok",
            total_chunks=result.total_chunks,
            documents=[
                IngestedDocumentResponse(
                    filename=d.filename, chunks_count=d.chunks_count, skipped=d.skipped
                )
                for d in result.documents
            ],
        )
