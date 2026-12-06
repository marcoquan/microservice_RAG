import re

from src.common.chunking.base_chunking_strategy import ChunkingStrategy

_SENTENCE_SEP = re.compile(r"(?<=[.!?])\s+")


class FlatWindowChunkingStrategy(ChunkingStrategy):

    def __init__(self, max_chunk_size: int, chunk_overlap: int) -> None:
        self._max = max_chunk_size
        self._overlap = chunk_overlap

    def split(self, text: str) -> list[str]:
        sentences = [s.strip() for s in _SENTENCE_SEP.split(text.strip()) if s.strip()]
        chunks: list[str] = []
        window: list[str] = []
        current_len = 0

        for sentence in sentences:
            # una singola frase supera max → spezzala su spazi
            if len(sentence) > self._max:
                if window:
                    chunks.append(" ".join(window))
                # niente overlap attorno a una frase spezzata
                window = []
                current_len = 0
                chunks.extend(self._split_long(sentence))
                continue

            if current_len + len(sentence) + 1 > self._max and window:
                chunks.append(" ".join(window))
                window = window[-self._overlap:] if self._overlap else []
                current_len = sum(len(s) + 1 for s in window)
                # scarta le frasi di overlap più vecchie finché la nuova non ci sta
                while window and current_len + len(sentence) + 1 > self._max:
                    current_len -= len(window.pop(0)) + 1

            window.append(sentence)
            current_len += len(sentence) + 1

        if window:
            chunks.append(" ".join(window))

        return chunks

    def _split_long(self, text: str) -> list[str]:
        parts: list[str] = []
        while text:
            if len(text) <= self._max:
                parts.append(text)
                break
            cut = text.rfind(" ", 0, self._max)
            if cut == -1:
                cut = self._max
            parts.append(text[:cut].strip())
            text = text[cut:].strip()
        return parts
