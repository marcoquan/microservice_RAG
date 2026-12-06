from __future__ import annotations

import asyncio
import concurrent.futures
import os
from typing import TYPE_CHECKING

import eval._ragas_compat  # noqa: F401 — must run before any ragas import

# Load config.env as fallback for local runs (outside Docker)
def _load_config_env() -> None:
    import pathlib
    config_path = pathlib.Path(__file__).parent.parent / "config.env"
    if not config_path.exists():
        return
    with config_path.open() as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)

_load_config_env()

if TYPE_CHECKING:
    import datasets as hf_datasets

from eval.judge import build_judge, judge_model_name
from eval.runner import EvalRow


def _init_provider(provider: "HuggingFaceEmbeddingProvider") -> None:
    """Initialise provider by running post_construct() in a dedicated thread.
    Safe to call from inside an already-running asyncio event loop."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(asyncio.run, provider.post_construct())
        future.result()


def build_ragas_dataset(rows: list[EvalRow]) -> "hf_datasets.Dataset":
    """Converte list[EvalRow] in un HuggingFace Dataset nel formato atteso da RAGAS."""
    import datasets as hf_datasets

    return hf_datasets.Dataset.from_dict({
        "question": [r.question for r in rows],
        "answer": [r.answer for r in rows],
        "contexts": [r.contexts for r in rows],
        "ground_truth": [r.ground_truth for r in rows],
    })


def evaluate_with_ragas(
    ragas_dataset: "hf_datasets.Dataset",
    llm_judge: str | None = None,
) -> tuple[dict[str, float], dict[str, list[float]]]:
    """Esegue ragas.evaluate() con le metriche: faithfulness, context_precision,
    context_recall, answer_relevancy.
    llm_judge è il nome del modello giudice (opzionale, vedi eval/judge.py).
    Ritorna (medie per metrica, punteggi per domanda: metrica -> lista nell'ordine del dataset)."""
    from ragas import evaluate
    from ragas.metrics import (
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from src.common.embeddings.sync_langchain_embeddings import SyncLangchainEmbeddings
    from src.common.embeddings.huggingface_embedding_provider import HuggingFaceEmbeddingProvider

    model_name = judge_model_name(llm_judge)
    print(f"Modello giudice: {model_name}")
    llm = build_judge(model_name, api_key=os.environ.get("ANTHROPIC_API_KEY"))

    provider = HuggingFaceEmbeddingProvider()
    _init_provider(provider)

    embeddings = LangchainEmbeddingsWrapper(
        SyncLangchainEmbeddings(provider=provider)
    )

    metrics = [faithfulness, context_precision, context_recall, answer_relevancy]
    for m in metrics:
        m.llm = llm
        if hasattr(m, "embeddings"):
            m.embeddings = embeddings

    # NOTE: ragas.evaluate() cattura le eccezioni degli embedding e le sostituisce
    # con vettori nulli (answer_relevancy ~0).
    result = evaluate(ragas_dataset, metrics=metrics)

    def _mean(values: object) -> float:
        if isinstance(values, (int, float)):
            return float(values)
        vals = [v for v in values if v is not None]
        return sum(vals) / len(vals) if vals else 0.0

    names = ["faithfulness", "context_precision", "context_recall", "answer_relevancy"]
    per_question = {name: [float(v) if v is not None else float("nan") for v in result[name]] for name in names}
    return {name: _mean(result[name]) for name in names}, per_question
