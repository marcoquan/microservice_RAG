import httpx
from pydantic import BaseModel


class RagResponse(BaseModel):
    answer: str
    sources: list[str]


async def query_rag(
    client: httpx.AsyncClient,
    base_url: str,
    question: str,
    timeout: float = 120.0,
) -> RagResponse:
    """Chiama POST {base_url}/query con body {"question": question}.
    Ritorna RagResponse con answer e sources.
    Lancia httpx.HTTPStatusError o httpx.TimeoutException in caso di errore."""
    response = await client.post(
        f"{base_url}/query",
        json={"question": question},
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    return RagResponse(
        answer=data.get("answer", ""),
        sources=data.get("sources", []),
    )
