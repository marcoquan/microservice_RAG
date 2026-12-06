import asyncio
import uuid

import chromadb
import pytest

from src.common.configs.chunking_config import settings as chunking_settings
from src.common.connectors import ChromaConnector
from src.common.embeddings.embedding_provider import EmbeddingProvider
from src.core.entities.document import Document
from src.core.mappers.ingest_mapper import IngestMapper
from src.core.repositories.vector_store_repository import VectorStoreRepository
from src.core.services.chunker_service import ChunkerService
from src.core.services.document_loader_service import DocumentLoaderService
from src.core.services.ingest_service import IngestService

LONG_TEXT = "Prima frase del testo. Seconda frase del testo. Terza frase del testo."


class FakeEmbedder(EmbeddingProvider):
    """Sostituisce il provider remoto: vettori fittizi, conta le chiamate."""

    def __init__(self) -> None:
        self.calls = 0
        self.fail = False

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        if self.fail:
            raise ConnectionError("provider non raggiungibile")
        return [[1.0, float(len(t))] for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return [1.0, float(len(text))]


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch):
    monkeypatch.setattr(chunking_settings, "max_chunk_size", 30)
    monkeypatch.setattr(chunking_settings, "chunk_overlap", 0)


@pytest.fixture
def repository():
    connector = ChromaConnector()
    connector._client = chromadb.EphemeralClient()
    repo = VectorStoreRepository(connector)
    repo._collection = connector._client.create_collection(f"test_{uuid.uuid4().hex}")
    return repo


@pytest.fixture
def embedder():
    return FakeEmbedder()


def ingest(repository, embedder, path):
    service = IngestService(DocumentLoaderService(), ChunkerService(), embedder, repository)
    return asyncio.run(service.ingest(Document(id="", source_path=str(path), content="")))


def stored_texts(repository):
    return sorted(repository._collection.get()["documents"])


def test_unchanged_file_is_skipped_without_embedding(tmp_path, repository, embedder):
    file = tmp_path / "a.txt"
    file.write_text(LONG_TEXT)
    ingest(repository, embedder, file)

    result = ingest(repository, embedder, file)

    assert embedder.calls == 1
    assert result.documents[0].skipped is True
    assert result.total_chunks == 0


def test_modified_file_replaces_all_its_chunks(tmp_path, repository, embedder):
    file = tmp_path / "a.txt"
    file.write_text(LONG_TEXT)
    ingest(repository, embedder, file)
    file.write_text("Testo nuovo.")

    result = ingest(repository, embedder, file)

    assert stored_texts(repository) == ["Testo nuovo."]
    assert result.documents[0].skipped is False
    assert result.total_chunks == 1


def test_modified_file_leaves_other_files_untouched(tmp_path, repository, embedder):
    (tmp_path / "a.txt").write_text("Testo di a.")
    (tmp_path / "b.txt").write_text("Testo di b.")
    ingest(repository, embedder, tmp_path)
    (tmp_path / "a.txt").write_text("Testo nuovo di a.")

    ingest(repository, embedder, tmp_path)

    assert stored_texts(repository) == ["Testo di b.", "Testo nuovo di a."]


def test_changed_chunking_settings_reindex_unchanged_file(tmp_path, repository, embedder, monkeypatch):
    file = tmp_path / "a.txt"
    file.write_text(LONG_TEXT)
    ingest(repository, embedder, file)
    monkeypatch.setattr(chunking_settings, "max_chunk_size", 200)

    ingest(repository, embedder, file)

    assert stored_texts(repository) == [LONG_TEXT]


def test_embedding_failure_keeps_previous_chunks(tmp_path, repository, embedder):
    file = tmp_path / "a.txt"
    file.write_text("Testo originale.")
    ingest(repository, embedder, file)
    file.write_text("Testo nuovo.")
    embedder.fail = True

    with pytest.raises(ConnectionError):
        ingest(repository, embedder, file)

    assert stored_texts(repository) == ["Testo originale."]


def test_search_returns_document_id_and_index(tmp_path, repository, embedder):
    file = tmp_path / "a.txt"
    file.write_text(LONG_TEXT)
    ingest(repository, embedder, file)

    chunks = asyncio.run(repository.search([1.0, 1.0], top_k=3))

    assert len(chunks) == 3
    for chunk in chunks:
        assert chunk.id == f"{chunk.document_id}_{chunk.index}"


def test_response_reports_skipped_documents(tmp_path, repository, embedder):
    file = tmp_path / "a.txt"
    file.write_text("Testo.")
    ingest(repository, embedder, file)

    response = IngestMapper.from_result_to_response(ingest(repository, embedder, file))

    assert response.documents[0].model_dump() == {"filename": "a.txt", "chunks_count": 0, "skipped": True}
