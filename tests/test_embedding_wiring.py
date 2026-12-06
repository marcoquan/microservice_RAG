from pathlib import Path

from src.common.core import SERVICE_REGISTRY
from src.common.embeddings import EmbeddingProvider

ROOT = Path(__file__).resolve().parents[1]


def test_only_huggingface_is_registered_as_embedding_provider():
    names = [i["class"].__name__ for i in SERVICE_REGISTRY if i["key"] is EmbeddingProvider]
    assert names == ["HuggingFaceEmbeddingProvider"]


def test_no_geai_references_in_code():
    files = [*ROOT.glob("src/**/*.py"), *ROOT.glob("eval/**/*.py"), ROOT / "pyproject.toml"]
    offenders = [str(f) for f in files
                 if any(w in f.read_text().lower() for w in ("pygeai", "geaiemb", "geai_emb", "geaiembedding"))]
    assert offenders == []
