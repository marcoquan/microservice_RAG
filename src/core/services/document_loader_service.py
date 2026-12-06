import hashlib
import os
import glob

from langchain_community.document_loaders import (
    TextLoader,
    PyMuPDFLoader,
    UnstructuredMarkdownLoader,
    UnstructuredWordDocumentLoader,
)

from src.common.core import service
from src.common.services import _Service
from src.core.entities.document import Document

_LOADERS = {
    ".txt": TextLoader,
    ".md": UnstructuredMarkdownLoader,
    ".pdf": PyMuPDFLoader,
    ".docx": UnstructuredWordDocumentLoader,
}


@service
class DocumentLoaderService(_Service):

    def __init__(self) -> None:
        pass

    @_Service._log_and_handle_errors
    async def load(self, source_path: str) -> list[Document]:
        files = self._list_files(source_path)
        documents: list[Document] = []
        for file_path in files:
            ext = os.path.splitext(file_path)[1].lower()
            loader_cls = _LOADERS.get(ext)
            if loader_cls is None:
                self.logger.warning("Formato non supportato, salto: %s", file_path)
                continue
            try:
                parts = loader_cls(file_path).load()
                content = "\n\n".join(p.page_content for p in parts).strip()
                if not content:
                    self.logger.warning("Documento vuoto, salto: %s", file_path)
                    continue
                documents.append(self._to_document(file_path, source_path, content))
            except Exception as e:
                self.logger.exception("Errore nel caricamento di %s: %s", file_path, e)
        return documents

    @staticmethod
    def _list_files(source_path: str) -> list[str]:
        if os.path.isdir(source_path):
            paths = glob.glob(os.path.join(source_path, "**", "*"), recursive=True)
            return [p for p in paths
                    if os.path.isfile(p) and not os.path.basename(p).startswith(".")]
        return [source_path]

    @staticmethod
    def _to_document(file_path: str, base: str, content: str) -> Document:
        rel = os.path.relpath(file_path, base) if os.path.isdir(base) else os.path.basename(file_path)
        category = rel.split(os.sep)[0] if os.sep in rel else "general"
        return Document(
            id=hashlib.md5(file_path.encode()).hexdigest(),
            source_path=file_path,
            content=content,
            metadata={"filename": os.path.basename(file_path), "category": category},
        )