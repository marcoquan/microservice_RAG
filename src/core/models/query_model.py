from pydantic import BaseModel, Field


class QueryModel(BaseModel):
    question: str
    answer: str | None = None
    sources: list[str] = Field(default_factory=list)
