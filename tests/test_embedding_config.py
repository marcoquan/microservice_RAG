import re

import pytest
from pydantic import ValidationError

from src.common.configs.embedding_config import EmbeddingSettings
from src.common.embeddings.naming import model_scoped_name

VALID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,510}[a-zA-Z0-9]$")


def test_defaults(monkeypatch):
    for name in ("EMBEDDING_MODEL", "EMBEDDING_DEVICE", "EMBEDDING_BATCH_SIZE"):
        monkeypatch.delenv(name, raising=False)
    s = EmbeddingSettings(_env_file=None)
    assert (s.model, s.device, s.batch_size) == ("BAAI/bge-m3", "auto", 8)


def test_model_name_is_stripped(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "  org/model  ")
    assert EmbeddingSettings(_env_file=None).model == "org/model"


@pytest.mark.parametrize("var,value", [
    ("EMBEDDING_MODEL", "   "), ("EMBEDDING_DEVICE", "gpu"), ("EMBEDDING_BATCH_SIZE", "0")])
def test_invalid_values_are_rejected(monkeypatch, var, value):
    monkeypatch.setenv(var, value)
    with pytest.raises(ValidationError):
        EmbeddingSettings(_env_file=None)


def test_scoped_name_is_readable_and_stable():
    name = model_scoped_name("rag_documents", "BAAI/bge-m3")
    assert name.startswith("rag_documents__baai-bge-m3-")
    assert name == model_scoped_name("rag_documents", "BAAI/bge-m3")


@pytest.mark.parametrize("model", ["BAAI/bge-m3", "org/" + "x" * 700, "org/model..v2_", "/models/local dir/"])
def test_scoped_name_is_valid_for_chroma(model):
    name = model_scoped_name("rag_documents", model)
    assert VALID.match(name) and ".." not in name


def test_similar_models_get_different_names():
    assert model_scoped_name("c", "a/b-c") != model_scoped_name("c", "a-b/c")
