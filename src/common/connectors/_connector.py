from abc import ABC, abstractmethod

from src.common.loggers import get_logger


class _Connector(ABC):
    """Classe base dei connettori verso un datastore (SQL, vector database, ...).

    Un connettore possiede la connessione e il suo ciclo di vita; non contiene logica di dominio.
    I repository lo ricevono nel costruttore (iniettato dal resolver).
    """

    logger = get_logger(__name__)

    @abstractmethod
    async def post_construct(self) -> None:
        """Apre la connessione (chiamato all'avvio, dopo la creazione di tutti i servizi)."""

    @abstractmethod
    async def ping(self) -> bool:
        """True se il datastore risponde."""

    @abstractmethod
    async def close(self) -> None:
        """Rilascia la connessione (chiamato allo spegnimento)."""
