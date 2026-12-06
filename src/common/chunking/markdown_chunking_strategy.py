import re

from src.common.chunking.base_chunking_strategy import ChunkingStrategy

_HEADING = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)


class MarkdownChunkingStrategy(ChunkingStrategy):

    def __init__(self, max_chunk_size: int, min_chunk_size: int) -> None:
        self._max = max_chunk_size
        self._min = min_chunk_size

    def split(self, text: str) -> list[str]:
        sections = self._parse_sections(text)
        sections = self._merge_short(sections)
        chunks: list[str] = []
        for heading, body in sections:
            full = f"{heading}\n\n{body}".strip() if heading else body.strip()
            if len(full) <= self._max:
                if full:
                    chunks.append(full)
            else:
                chunks.extend(self._split_long(heading, full))
        return chunks

    def _parse_sections(self, text: str) -> list[tuple[str, str]]:
        """Returns list of (heading_line, body_text) pairs."""
        matches = list(_HEADING.finditer(text))
        if not matches:
            return [("", text)]

        sections: list[tuple[str, str]] = []
        # text before first heading
        preamble = text[: matches[0].start()].strip()
        if preamble:
            sections.append(("", preamble))

        for i, m in enumerate(matches):
            heading = m.group(0)
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            body = text[start:end].strip()
            sections.append((heading, body))

        return sections

    def _merge_short(self, sections: list[tuple[str, str]]) -> list[tuple[str, str]]:
        merged: list[tuple[str, str]] = []
        for heading, body in sections:
            content = f"{heading}\n\n{body}".strip() if heading else body
            if merged and len(content) < self._min:
                prev_h, prev_b = merged[-1]
                merged[-1] = (prev_h, f"{prev_b}\n\n{content}".strip())
            else:
                merged.append((heading, body))
        return merged

    def _split_long(self, heading: str, text: str) -> list[str]:
        """Spezza testo lungo in sotto-chunk, ciascuno preceduto dall'heading."""
        parts: list[str] = []
        remaining = text
        while len(remaining) > self._max:
            cut = remaining.rfind(" ", 0, self._max)
            if cut == -1:
                cut = self._max
            part = remaining[:cut].strip()
            # prepend heading if not already there
            if heading and not part.startswith(heading):
                part = f"{heading}\n\n{part}"
            parts.append(part)
            remaining = remaining[cut:].strip()
            # prepend heading to remainder too
            if heading and remaining and not remaining.startswith(heading):
                remaining = f"{heading}\n\n{remaining}"
        if remaining:
            parts.append(remaining)
        return parts
