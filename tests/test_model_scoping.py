import asyncio

import chromadb

from src.common.agents import claude_agent
from src.common.connectors import ChromaConnector, chroma_connector
from src.common.configs.embedding_config import settings as emb
from src.common.embeddings.naming import model_scoped_name
from src.core.repositories import vector_store_repository as repo_module


def test_each_model_uses_its_own_collection(monkeypatch):
    client = chromadb.EphemeralClient()
    monkeypatch.setattr(chroma_connector.chromadb, "HttpClient", lambda **kw: client)
    connector = ChromaConnector()
    asyncio.run(connector.post_construct())
    names = []
    for model in ("org/a", "org/b"):
        monkeypatch.setattr(emb, "model", model)
        repo = repo_module.VectorStoreRepository(connector)
        asyncio.run(repo.post_construct())
        names.append(repo._collection.name)
    assert names == [model_scoped_name("rag_documents", m) for m in ("org/a", "org/b")]


def test_semantic_cache_index_is_scoped_by_model(monkeypatch):
    seen = {}
    monkeypatch.setattr(claude_agent, "ThreadedRedisSemanticCache", lambda **kw: seen.update(kw))
    monkeypatch.setattr(claude_agent, "set_llm_cache", lambda cache: None)
    monkeypatch.setattr(claude_agent, "ChatAnthropic", lambda **kw: (lambda value: value))
    monkeypatch.setattr(claude_agent.redis_settings, "cache_enable", True)
    monkeypatch.setattr(emb, "model", "org/a")
    asyncio.run(claude_agent.ClaudeAgent(embedder=object()).post_construct())
    assert seen["name"] == model_scoped_name("llmcache", "org/a")


def test_llm_is_created_without_sampling_parameters(monkeypatch):
    # i modelli Claude recenti rispondono 400 se ricevono temperature/top_p/top_k
    seen = {}

    def fake_llm(**kwargs):
        seen.update(kwargs)
        return lambda value: value

    monkeypatch.setattr(claude_agent, "ChatAnthropic", fake_llm)
    monkeypatch.setattr(claude_agent.redis_settings, "cache_enable", False)
    asyncio.run(claude_agent.ClaudeAgent(embedder=object()).post_construct())
    assert seen and not {"temperature", "top_p", "top_k"} & seen.keys()
