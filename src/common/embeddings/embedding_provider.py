from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Vettorizza un batch di testi (usato in ingest)."""
        ...

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        """Vettorizza una singola query (usato in query)."""
        ...
