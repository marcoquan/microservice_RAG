from src.common.core import service
from src.common.services import _Service
from src.common.embeddings.embedding_provider import EmbeddingProvider
from src.core.entities.document import Document
from src.core.models.ingest_result import IngestedDocument, IngestResult
from src.core.repositories.vector_store_repository import VectorStoreRepository
from src.core.services.document_loader_service import DocumentLoaderService
from src.core.services.chunker_service import ChunkerService


@service
class IngestService(_Service):

    def __init__(
        self,
        loader: DocumentLoaderService,
        chunker: ChunkerService,
        embedder: EmbeddingProvider,
        repository: VectorStoreRepository,
    ) -> None:
        self.loader = loader
        self.chunker = chunker
        self.embedder = embedder
        self.repository = repository

    @_Service._log_and_handle_errors
    async def ingest(self, document: Document) -> IngestResult:
        documents = await self.loader.load(document.source_path)
        result = IngestResult()
        for doc in documents:
            filename = doc.metadata.get("filename", doc.source_path)
            stored_hash = await self.repository.get_content_hash(doc.id)
            if stored_hash == self.chunker.content_hash(doc):
                self.logger.info("Documento invariato, salto: %s", filename)
                result.documents.append(
                    IngestedDocument(filename=filename, chunks_count=0, skipped=True)
                )
                continue
            chunks = await self.chunker.chunk(doc)
            if not chunks:
                continue
            vectors = await self.embedder.embed_texts([c.text for c in chunks])
            for chunk, vector in zip(chunks, vectors):
                chunk.embedding = vector
            # si cancella solo dopo gli embedding: se falliscono restano i vecchi blocchi
            await self.repository.delete_document(doc.id)
            await self.repository.add_chunks(chunks)
            result.documents.append(
                IngestedDocument(
                    filename=filename,
                    chunks_count=len(chunks),
                )
            )
        return result
