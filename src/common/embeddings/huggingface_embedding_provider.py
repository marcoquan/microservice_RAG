import asyncio
import threading
from typing import TYPE_CHECKING

from src.common.configs.embedding_config import settings
from src.common.core import service
from src.common.embeddings.embedding_provider import EmbeddingProvider
from src.common.loggers import get_logger
from src.common.services import _Service

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = get_logger(__name__)


def load_model(model_name: str, device: str) -> "SentenceTransformer":
    """Carica il modello da Hugging Face, scaricandolo se non è in cache."""
    try:
        from sentence_transformers import SentenceTransformer

        target = None if device == "auto" else device
        try:
            return SentenceTransformer(model_name, device=target)
        except Exception as online_error:
            # senza rete la libreria non ripiega da sola sulla cache: si riprova solo in locale
            try:
                model = SentenceTransformer(model_name, device=target, local_files_only=True)
            except Exception:
                raise online_error
            logger.warning("Hugging Face non raggiungibile, '%s' caricato dalla cache.", model_name)
            return model
    except Exception as e:
        raise RuntimeError(
            f"Impossibile caricare il modello di embedding '{model_name}': {e}"
        ) from e


@service(None, as_type=EmbeddingProvider)
class HuggingFaceEmbeddingProvider(_Service, EmbeddingProvider):

    def __init__(self) -> None:
        self._model: "SentenceTransformer | None" = None
        # lock di thread e non asyncio.Lock: il ponte sync usa un altro event loop
        self._lock = threading.Lock()

    async def post_construct(self) -> None:
        self._model = await asyncio.to_thread(load_model, settings.model, settings.device)
        self.logger.info(
            "HuggingFaceEmbeddingProvider pronto (model=%s, device=%s).",
            settings.model,
            settings.device,
        )

    def _encode(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        size = settings.batch_size
        # lock per batch: una query non aspetta la fine di un'intera ingestione
        for start in range(0, len(texts), size):
            with self._lock:
                vectors.extend(self._model.encode(
                    texts[start:start + size],
                    batch_size=size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                ).tolist())
        return vectors

    @_Service._log_and_handle_errors
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await asyncio.to_thread(self._encode, texts)

    @_Service._log_and_handle_errors
    async def embed_query(self, text: str) -> list[float]:
        return (await self.embed_texts([text]))[0]
