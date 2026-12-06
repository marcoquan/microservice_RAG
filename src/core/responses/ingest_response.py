from pydantic import BaseModel


class IngestedDocumentResponse(BaseModel):
    filename: str
    chunks_count: int
    skipped: bool = False


class IngestResponse(BaseModel):
    status: str
    total_chunks: int
    documents: list[IngestedDocumentResponse]
