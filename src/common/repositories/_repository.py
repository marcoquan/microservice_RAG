import functools
import inspect
from abc import ABC
from typing import Generic, TypeVar, get_type_hints

from src.common.connectors import _Connector
from src.common.loggers import get_logger

C = TypeVar("C", bound=_Connector)


class _Repository(ABC, Generic[C]):
    """
    Classe base per tutti i Repository: accesso a un datastore, senza logica di business.

    Fornisce:
    1. Il connettore (SQL, vector database, ...) in `self.connector`.
    2. Un decoratore per la gestione standard di log ed eccezioni.

    Il resolver delle dipendenze legge i type hint del costruttore: ogni repository deve quindi
    dichiarare il proprio connettore nel proprio `__init__`:

        @service
        class VectorStoreRepository(_Repository[ChromaConnector]):
            def __init__(self, connector: ChromaConnector) -> None:
                super().__init__(connector)
    """

    logger = get_logger(__name__)

    def __init__(self, connector: C) -> None:
        self.connector = connector

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        hint = get_type_hints(cls.__init__).get("connector")
        if not (inspect.isclass(hint) and issubclass(hint, _Connector)):
            raise TypeError(
                f"{cls.__name__}.__init__ deve dichiarare 'connector' con un tipo concreto di "
                f"_Connector (es. 'connector: ChromaConnector'), altrimenti il resolver non può iniettarlo"
            )

    @staticmethod
    def _log_and_handle_errors(func):
        """
        Decoratore statico per incapsulare il logging e la gestione
        delle eccezioni in tutti i metodi del repository.
        """

        # functools.wraps preserva il nome e i docstring del metodo originale
        @functools.wraps(func)
        async def wrapper(self, *args, **kwargs):
            self.logger.info(f"Esecuzione repository: {self.__class__.__name__}.{func.__name__}")
            try:
                result = await func(self, *args, **kwargs)
                self.logger.info(f"Metodo {self.__class__.__name__}.{func.__name__} completato.")
                return result
            except Exception as e:
                self.logger.exception(
                    f"Errore durante l'esecuzione di {self.__class__.__name__}.{func.__name__}: {e}"
                )
                # Rilancia l'eccezione per farla gestire ai livelli superiori
                raise

        return wrapper
