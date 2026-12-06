from typing import List, Type, Any, Dict

from src.common.loggers import get_logger

logger = get_logger(__name__)

SERVICE_REGISTRY: List[Dict[str, Any]] = []


def service(_cls: Type[Any], *, as_type: Type[Any] = None) -> Type[Any]:
    def wrapper(cls: Type[Any]) -> Type[Any]:
        # Se 'as_type' non è dato, usa la classe stessa come chiave
        key = as_type if as_type is not None else cls
        logger.debug(f"Registering service: {cls.__name__} as {key.__name__}")

        SERVICE_REGISTRY.append({"class": cls, "key": key})
        return cls

    # Permette di usarlo sia come @register_service che @register_service(as_type=...)
    if _cls is None:
        return wrapper
    return wrapper(_cls)
