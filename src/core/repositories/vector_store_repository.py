import chromadb

from src.common.core import service
from src.common.services import _Service
from src.common.configs.chroma_config import settings
from src.common.configs.embedding_config import settings as embedding_settings
from src.common.embeddings.naming import model_scoped_name
from src.core.entities.chunk import Chunk


@service
class VectorStoreRepository(_Service):

    def __init__(self) -> None:
        self._client: chromadb.HttpClient | None = None
        self._collection: chromadb.Collection | None = None

    async def post_construct(self) -> None:
        self._client = chromadb.HttpClient(host=settings.host, port=settings.port)
        # una collection per modello: dimensioni diverse non si scontrano
        name = model_scoped_name(settings.collection_name, embedding_settings.model)
        self._collection = self._client.get_or_create_collection(name=name)
        self.logger.info("ChromaDB collection '%s' pronta.", name)

    @_Service._log_and_handle_errors
    async def add_chunks(self, chunks: list[Chunk]) -> None:
        self._collection.add(
            ids=[c.id for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=[c.embedding for c in chunks],
            metadatas=[c.metadata for c in chunks],
        )

    @_Service._log_and_handle_errors
    async def get_content_hash(self, document_id: str) -> str | None:
        results = self._collection.get(
            where={"document_id": document_id}, limit=1, include=["metadatas"]
        )
        if not results["ids"]:
            return None
        return results["metadatas"][0].get("content_hash")

    @_Service._log_and_handle_errors
    async def delete_document(self, document_id: str) -> None:
        self._collection.delete(where={"document_id": document_id})

    @_Service._log_and_handle_errors
    async def search(self, query_embedding: list[float], top_k: int = 5) -> list[Chunk]:
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "embeddings", "metadatas"],
        )
        chunks: list[Chunk] = []
        for i, chunk_id in enumerate(results["ids"][0]):
            chunks.append(
                Chunk(
                    id=chunk_id,
                    document_id=results["metadatas"][0][i].get("document_id", ""),
                    index=results["metadatas"][0][i].get("index", i),
                    text=results["documents"][0][i],
                    embedding=results["embeddings"][0][i],
                    metadata=results["metadatas"][0][i],
                )
            )
        return chunks
