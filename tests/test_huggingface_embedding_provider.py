import asyncio
import sys
import threading
import time

import numpy as np
import pytest

from src.common.embeddings import download_model
from src.common.embeddings import huggingface_embedding_provider as hf


class FakeModel:
    def __init__(self):
        self.calls, self.active, self.max_active = [], 0, 0
        self._guard = threading.Lock()

    def encode(self, texts, **kwargs):
        with self._guard:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        time.sleep(0.02)
        with self._guard:
            self.active -= 1
        self.calls.append((list(texts), kwargs))
        return np.array([[float(len(t)), 1.0] for t in texts])


@pytest.fixture
def model(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(hf, "load_model", lambda name, device: fake)
    return fake


@pytest.fixture
def provider(model, monkeypatch):
    monkeypatch.setattr(hf.settings, "batch_size", 8)
    p = hf.HuggingFaceEmbeddingProvider()
    asyncio.run(p.post_construct())
    return p


def test_embed_texts_returns_normalized_batched_float_lists(provider, model):
    assert asyncio.run(provider.embed_texts(["ab", "abc"])) == [[2.0, 1.0], [3.0, 1.0]]
    kwargs = model.calls[0][1]
    assert kwargs["normalize_embeddings"] is True and kwargs["batch_size"] == 8


def test_embed_query_returns_single_vector(provider):
    assert asyncio.run(provider.embed_query("ab")) == [2.0, 1.0]


def test_empty_list_does_not_call_model(provider, model):
    assert asyncio.run(provider.embed_texts([])) == []
    assert model.calls == []


def test_calls_from_different_threads_are_serialized(provider, model):
    threads = [threading.Thread(target=lambda: asyncio.run(provider.embed_query("x"))) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(model.calls) == 4 and model.max_active == 1


def test_load_error_names_the_model(monkeypatch):
    class Broken:
        def __init__(self, *a, **k):
            raise OSError("rete assente")

    module = type(sys)("sentence_transformers")
    module.SentenceTransformer = Broken
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    with pytest.raises(RuntimeError, match="org/missing.*rete assente"):
        hf.load_model("org/missing", "auto")


def test_download_loads_configured_model_on_cpu(monkeypatch):
    seen = []
    monkeypatch.setattr(download_model, "load_model", lambda name, device: seen.append((name, device)))
    monkeypatch.setattr(download_model.settings, "model", "org/model")
    download_model.main()
    assert seen == [("org/model", "cpu")]


def test_download_failure_propagates(monkeypatch):
    def fail(name, device):
        raise RuntimeError("boom")

    monkeypatch.setattr(download_model, "load_model", fail)
    with pytest.raises(RuntimeError):
        download_model.main()


def test_long_list_releases_lock_between_batches(provider, model, monkeypatch):
    monkeypatch.setattr(hf.settings, "batch_size", 2)
    vectors = asyncio.run(provider.embed_texts(["a", "bb", "ccc", "dddd", "eeeee"]))
    assert [v[0] for v in vectors] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert [len(texts) for texts, _ in model.calls] == [2, 2, 1]


def _fake_sentence_transformers(monkeypatch, cached: bool):
    class Offline:
        def __init__(self, name, device=None, local_files_only=False):
            if not (local_files_only and cached):
                raise OSError("rete assente")

    module = type(sys)("sentence_transformers")
    module.SentenceTransformer = Offline
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    return Offline


def test_cached_model_loads_without_network(monkeypatch):
    cls = _fake_sentence_transformers(monkeypatch, cached=True)
    assert isinstance(hf.load_model("org/cached", "auto"), cls)


def test_uncached_model_without_network_reports_original_cause(monkeypatch):
    _fake_sentence_transformers(monkeypatch, cached=False)
    with pytest.raises(RuntimeError, match="org/missing.*rete assente"):
        hf.load_model("org/missing", "auto")
