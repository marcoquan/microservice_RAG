from pydantic import BaseModel, Field


class Chunk(BaseModel):
    id: str
    document_id: str
    index: int
    text: str
    embedding: list[float] | None = None
    metadata: dict = Field(default_factory=dict)
