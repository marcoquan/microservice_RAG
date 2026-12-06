import asyncio
import concurrent.futures

from langchain_core.embeddings import Embeddings

from src.common.embeddings.embedding_provider import EmbeddingProvider


class SyncLangchainEmbeddings(Embeddings):
    """Bridge sync→async per EmbeddingProvider: esegue i metodi async in un thread dedicato
    con il proprio event loop, evitando conflitti con l'event loop di uvicorn/FastAPI."""

    def __init__(self, provider: EmbeddingProvider) -> None:
        self._provider = provider

    def _run_async(self, coro):
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._run_async(self.aembed_documents(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._run_async(self.aembed_query(text))

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._provider.embed_texts(texts)

    async def aembed_query(self, text: str) -> list[float]:
        return await self._provider.embed_query(text)
