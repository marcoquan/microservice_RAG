"""Dataset ed esperimenti di valutazione su LangSmith."""
import math
import os
import uuid

from eval.dataset_io import GoldenRow
from eval.runner import EvalRow

# fisso: lo stesso testo di domanda dà sempre lo stesso id, quindi la sincronizzazione è ripetibile
_EXAMPLE_NAMESPACE = uuid.UUID("6f1c2c52-5d0e-4b0f-9c43-3a4d9b6f2a10")


def example_id(question: str) -> uuid.UUID:
    return uuid.uuid5(_EXAMPLE_NAMESPACE, question)


def sync_dataset(client, name: str, rows: list[GoldenRow]) -> tuple[int, int]:
    """Allinea il dataset LangSmith al file golden: crea le domande nuove, aggiorna le risposte
    attese cambiate, non cancella nulla. Ritorna (create, aggiornate)."""
    if not client.has_dataset(dataset_name=name):
        client.create_dataset(name, description="Golden set per la valutazione del RAG")
    existing = {str(e.id): e for e in client.list_examples(dataset_name=name)}

    create, update = [], []
    for row in rows:
        item = {
            "id": str(example_id(row.question)),
            "inputs": {"question": row.question},
            "outputs": {"ground_truth": row.ground_truth},
        }
        found = existing.get(item["id"])
        if found is None:
            create.append(item)
        elif found.outputs != item["outputs"]:
            update.append(item)
    if create:
        client.create_examples(dataset_name=name, examples=create)
    if update:
        client.update_examples(dataset_name=name, updates=update)
    return len(create), len(update)


def log_experiment(
    client,
    dataset_name: str,
    rows: list[EvalRow],
    scores: dict[str, list[float]],
    metadata: dict,
    prefix: str,
) -> str:
    """Registra un esperimento: per ogni domanda le risposte già ottenute e un punteggio per
    ciascuna metrica (scores[metrica][i] è il punteggio di rows[i]). Ritorna il nome."""
    position = {row.question: i for i, row in enumerate(rows)}
    examples = [
        e for e in client.list_examples(dataset_name=dataset_name)
        if e.inputs["question"] in position
    ]

    def target(inputs: dict) -> dict:
        row = rows[position[inputs["question"]]]
        return {"answer": row.answer, "contexts": row.contexts}

    def evaluator_for(metric: str):
        def evaluate(inputs: dict, outputs: dict) -> dict:
            value = scores[metric][position[inputs["question"]]]
            missing = value is None or math.isnan(value)
            return {"key": metric, "score": None if missing else float(value)}
        return evaluate

    def latency_evaluator(inputs: dict, outputs: dict) -> dict:
        # tempo reale di /query: il target qui riproduce risposte già ottenute e durerebbe 0 s
        value = rows[position[inputs["question"]]].latency_seconds
        return {"key": "latency_seconds", "score": value}

    results = client.evaluate(
        target,
        data=examples,
        evaluators=[evaluator_for(metric) for metric in scores] + [latency_evaluator],
        experiment_prefix=prefix,
        metadata=metadata,
        max_concurrency=1,
    )
    return results.experiment_name


def run_metadata(judge_model: str, target: str, questions: int) -> dict:
    """Ciò che serve per confrontare due esperimenti."""
    return {
        "judge_model": judge_model,
        "embedding_model": os.environ.get("EMBEDDING_MODEL", "BAAI/bge-m3"),
        "app_model": os.environ.get("ANTHROPIC_MODEL", ""),
        "cache_score_threshold": os.environ.get("REDIS_SCORE_THRESHOLD", ""),
        "target": target,
        "questions": questions,
    }


def configuration_problems(environ) -> list[str]:
    """Il run richiede LangSmith: segnala subito ciò che manca, prima di spendere chiamate."""
    problems = []
    if str(environ.get("LANGCHAIN_TRACING_V2", "")).lower() != "true":
        problems.append("LANGCHAIN_TRACING_V2 deve essere 'true' (oppure usa --no-langsmith)")
    if not environ.get("LANGCHAIN_API_KEY"):
        problems.append("LANGCHAIN_API_KEY mancante")
    return problems
