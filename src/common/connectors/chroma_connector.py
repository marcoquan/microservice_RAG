import asyncio

import chromadb

from src.common.configs.chroma_config import settings
from src.common.connectors._connector import _Connector
from src.common.core import service


@service
class ChromaConnector(_Connector):

    def __init__(self) -> None:
        self._client: chromadb.ClientAPI | None = None

    async def post_construct(self) -> None:
        self._client = chromadb.HttpClient(host=settings.host, port=settings.port)
        self.logger.info("ChromaDB connesso (%s:%s).", settings.host, settings.port)

    def get_collection(self, name: str) -> chromadb.Collection:
        return self._client.get_or_create_collection(name=name)

    async def ping(self) -> bool:
        try:
            await asyncio.to_thread(self._client.heartbeat)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        # HttpClient non ha una chiusura esplicita: si rilascia il riferimento
        self._client = None
