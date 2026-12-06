import asyncio
import logging

import chromadb
import pytest

from src.common.connectors import ChromaConnector, _Connector, chroma_connector
from src.common.core import resolve_dependencies
from src.common.repositories import _Repository
from src.core.repositories import VectorStoreRepository


class FakeConnector(_Connector):
    async def post_construct(self) -> None: ...
    async def ping(self) -> bool:
        return True
    async def close(self) -> None: ...


# --- ChromaConnector -------------------------------------------------------

def test_chroma_connector_connects_with_configured_host_and_port(monkeypatch):
    seen = {}
    monkeypatch.setattr(chroma_connector.chromadb, "HttpClient", lambda **kw: seen.update(kw) or chromadb.EphemeralClient())
    monkeypatch.setattr(chroma_connector.settings, "host", "chroma.local")
    monkeypatch.setattr(chroma_connector.settings, "port", 9000)

    asyncio.run(ChromaConnector().post_construct())

    assert seen == {"host": "chroma.local", "port": 9000}


def test_chroma_connector_returns_the_named_collection():
    connector = ChromaConnector()
    connector._client = chromadb.EphemeralClient()
    assert connector.get_collection("docs_test").name == "docs_test"
    assert connector.get_collection("docs_test").name == "docs_test"  # idempotente


def test_ping_reflects_whether_chroma_answers():
    class Client:
        def __init__(self, ok): self.ok = ok
        def heartbeat(self):
            if not self.ok:
                raise ConnectionError("giù")
            return 1

    connector = ChromaConnector()
    connector._client = Client(True)
    assert asyncio.run(connector.ping()) is True
    connector._client = Client(False)
    assert asyncio.run(connector.ping()) is False


def test_close_releases_the_client():
    connector = ChromaConnector()
    connector._client = chromadb.EphemeralClient()
    asyncio.run(connector.close())
    assert connector._client is None


# --- _Repository ----------------------------------------------------------------

def test_repository_must_declare_its_connector():
    with pytest.raises(TypeError, match="connector"):
        class Undeclared(_Repository[FakeConnector]):
            pass


def test_repository_connector_must_be_a_connector_type():
    with pytest.raises(TypeError, match="connector"):
        class WrongType(_Repository):
            def __init__(self, connector: str) -> None:
                super().__init__(connector)


def test_repository_with_declared_connector_is_accepted_and_keeps_it():
    class Good(_Repository[FakeConnector]):
        def __init__(self, connector: FakeConnector) -> None:
            super().__init__(connector)

    connector = FakeConnector()
    assert Good(connector).connector is connector


def test_log_and_handle_errors_logs_and_reraises(caplog):
    class Boom(_Repository[FakeConnector]):
        def __init__(self, connector: FakeConnector) -> None:
            super().__init__(connector)

        @_Repository._log_and_handle_errors
        async def fail(self):
            raise ValueError("rotto")

    with caplog.at_level(logging.ERROR), pytest.raises(ValueError):
        asyncio.run(Boom(FakeConnector()).fail())

    assert "Boom.fail" in caplog.text and "rotto" in caplog.text


# --- iniezione ---------------------------------------------------------------

def test_resolver_injects_the_chroma_connector_before_the_repository():
    instances = resolve_dependencies()
    repo = next(i for i in instances if isinstance(i, VectorStoreRepository))
    assert isinstance(repo.connector, ChromaConnector)
    assert instances.index(repo.connector) < instances.index(repo)
