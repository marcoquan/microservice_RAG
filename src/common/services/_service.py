from abc import ABC
import functools
from pydantic import BaseModel
from src.common.loggers import get_logger


class _Service(ABC):
    logger = get_logger(__name__)

    @staticmethod
    def _log_and_handle_errors(func):
        """
        Decoratore statico per incapsulare il logging e la gestione
        delle eccezioni in tutti i metodi del Service.
        """

        @functools.wraps(func)
        async def wrapper(self, *args, **kwargs):

            self.logger.info(
                f"Esecuzione Service: {self.__class__.__name__}.{func.__name__}"
            )
            
            try:
                result = await func(self, *args, **kwargs)
                
                self.logger.info(
                    f"Metodo {self.__class__.__name__}.{func.__name__} completato."
                )
                return result
                
            except Exception as e:
                self.logger.exception(
                    f"Errore durante l'esecuzione di {self.__class__.__name__}.{func.__name__}: {e}"
                )
                raise

        return wrapper