from pydantic import BaseModel, Field


class Document(BaseModel):
    id: str
    source_path: str
    content: str
    metadata: dict = Field(default_factory=dict)
