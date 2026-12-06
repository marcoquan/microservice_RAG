import json
import random

from pydantic import BaseModel, ValidationError


class GoldenRow(BaseModel):
    question: str
    ground_truth: str
    reference_contexts: list[str] | None = None


def load_dataset(path: str, sample: int | None = None) -> list[GoldenRow]:
    """Legge golden.jsonl, valida ogni riga con Pydantic, campiona se sample != None."""
    import os
    if not os.path.exists(path):
        raise ValueError(f"Dataset file not found: {path}")

    rows: list[GoldenRow] = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(GoldenRow.model_validate(json.loads(line)))
            except (json.JSONDecodeError, ValidationError) as exc:
                raise ValueError(f"Invalid row at line {i} in {path}: {exc}") from exc

    if sample is not None and sample < len(rows):
        rows = random.sample(rows, sample)

    return rows
