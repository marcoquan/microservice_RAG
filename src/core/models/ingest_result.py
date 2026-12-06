from pydantic import BaseModel, Field


class IngestedDocument(BaseModel):
    filename: str
    chunks_count: int
    skipped: bool = False


class IngestResult(BaseModel):
    documents: list[IngestedDocument] = Field(default_factory=list)

    @property
    def total_chunks(self) -> int:
        return sum(d.chunks_count for d in self.documents)
