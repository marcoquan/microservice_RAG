from pydantic import BaseModel


class IngestRequest(BaseModel):
    file_path: str
