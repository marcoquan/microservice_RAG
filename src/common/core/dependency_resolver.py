import inspect
from typing import Dict, List, Type, Any, get_origin, Annotated, get_args

from src.common.core import SERVICE_REGISTRY
from src.common.loggers import get_logger

logger = get_logger(__name__)


def resolve_dependencies() -> List[Any]:
    instantiated: Dict[Type, Any] = {}
    resolving: set[Type] = set()

    # Mappa i tipi di servizio alle loro classi per una ricerca rapida
    service_map: Dict[Type, Type] = {
        item["key"]: item["class"]
        for item in SERVICE_REGISTRY
        # service_cls: service_cls for service_cls in SERVICE_REGISTRY
    }

    def _resolve(key: Type) -> Any:
        if key in instantiated:
            return instantiated[key]

        if key not in service_map:
            raise TypeError(f"No service registered for type: {key.__name__}")

        if key in resolving:
            raise RuntimeError(f"Circular dependency for: {key.__name__}")

        resolving.add(key)

        cls_to_build = service_map[key]  # Prende la classe concreta

        dependencies = {}
        signature = inspect.signature(cls_to_build.__init__)
        for param in signature.parameters.values():
            if param.name == "self":
                continue

            param_type = param.annotation
            if get_origin(param_type) is Annotated:
                param_type = get_args(param_type)[0]
            if param_type in service_map:
                dependencies[param.name] = _resolve(
                    param_type
                )  # Risolve per chiave/tipo

        instance = cls_to_build(**dependencies)
        instantiated[key] = instance  # Salva l'istanza usando la CHIAVE
        resolving.remove(key)
        return instance

    for key in service_map:
        if key not in instantiated:
            _resolve(key)

    return list(instantiated.values())
