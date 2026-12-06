"""Decide se una valutazione è superata."""
import math

THRESHOLD_TOLERANCE = 0.02


def find_problems(
    metrics: dict[str, float],
    thresholds: dict[str, float],
    expected: int,
    received: int,
) -> list[str]:
    """Elenco dei motivi per cui il run non è superato (vuoto = superato)."""
    problems: list[str] = []
    if received < expected:
        problems.append(f"{expected - received} domande su {expected} senza risposta dal RAG")
    for name, value in metrics.items():
        threshold = thresholds.get(name, 0.0)
        if math.isnan(value):
            problems.append(f"{name}: metrica non calcolata (chiamata al giudice o agli embedding fallita)")
        elif value < threshold - THRESHOLD_TOLERANCE:
            problems.append(f"{name}: {value:.4f} sotto la soglia {threshold:.4f}")
    return problems
