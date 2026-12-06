import hashlib
import json
import os

from src.common.core import service
from src.common.services import _Service
from src.common.configs.chunking_config import settings as chunking_settings
from src.core.entities.chunk import Chunk
from src.core.entities.document import Document
from src.common.chunking import FlatWindowChunkingStrategy
from src.common.chunking import MarkdownChunkingStrategy
from src.common.chunking import ChunkingStrategy

# da incrementare quando cambia il codice di una strategia: forza la reindicizzazione
_CHUNKING_VERSION = 2


@service
class ChunkerService(_Service):

    def __init__(self) -> None:
        flat = FlatWindowChunkingStrategy(
            max_chunk_size=chunking_settings.max_chunk_size,
            chunk_overlap=chunking_settings.chunk_overlap,
        )
        markdown = MarkdownChunkingStrategy(
            max_chunk_size=chunking_settings.max_chunk_size,
            min_chunk_size=chunking_settings.min_chunk_size,
        )
        self._strategies: dict[str, ChunkingStrategy] = {
            ".md": markdown,
            ".txt": flat,
            ".pdf": flat,
            ".docx": flat,
        }
        self._default = flat

    def content_hash(self, document: Document) -> str:
        """Cambia se cambia il contenuto o il modo in cui verrebbe spezzato."""
        strategy = self._strategy_for(document)
        fingerprint = [_CHUNKING_VERSION, type(strategy).__name__, vars(strategy), document.content]
        return hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()

    def _strategy_for(self, document: Document) -> ChunkingStrategy:
        filename = document.metadata.get("filename") or document.source_path
        ext = os.path.splitext(filename)[1].lower()
        return self._strategies.get(ext, self._default)

    @_Service._log_and_handle_errors
    async def chunk(self, document: Document) -> list[Chunk]:
        filename = document.metadata.get("filename") or document.source_path
        strategy = self._strategy_for(document)
        content_hash = self.content_hash(document)
        self.logger.info("Chunking '%s' con strategia %s", filename, type(strategy).__name__)

        blocks = strategy.split(document.content)
        return [
            Chunk(
                id=f"{document.id}_{i}",
                document_id=document.id,
                index=i,
                text=block,
                metadata={
                    **document.metadata,
                    "document_id": document.id,
                    "index": i,
                    "content_hash": content_hash,
                },
            )
            for i, block in enumerate(blocks)
            if block.strip()
        ]
