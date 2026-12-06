from abc import ABC, abstractmethod


class ChunkingStrategy(ABC):

    @abstractmethod
    def split(self, text: str) -> list[str]:
        """Divide il testo grezzo in blocchi testuali pronti a diventare Chunk."""
        ...
