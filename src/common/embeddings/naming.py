import hashlib
import re


def model_scoped_name(base: str, model: str) -> str:
    """Nome di collection/indice distinto per modello e valido per ChromaDB."""
    slug = re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")[:60]
    digest = hashlib.sha1(model.encode()).hexdigest()[:8]
    return f"{base}__{slug}-{digest}"
