import argparse
import asyncio
import os
import sys

from eval.dataset_io import load_dataset
from eval.evaluator import build_ragas_dataset, evaluate_with_ragas
from eval.gate import THRESHOLD_TOLERANCE, find_problems
from eval.langsmith_store import (
    configuration_problems, log_experiment, run_metadata, sync_dataset,
)
from eval.judge import judge_model_name
from eval.runner import latency_summary, run_batch


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RAG Evaluation Harness")
    parser.add_argument("--dataset", default="eval/datasets/golden.jsonl")
    parser.add_argument("--target", default="http://localhost:8002")
    parser.add_argument("--sample", type=int, default=None)
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument("--min-faithfulness", type=float, default=0.0)
    parser.add_argument("--min-context-precision", type=float, default=0.0)
    parser.add_argument("--min-context-recall", type=float, default=0.0)
    # TODO: raise thresholds to meaningful values (e.g. 0.7) once baseline is confirmed
    parser.add_argument("--min-answer-relevancy", type=float, default=0.0)
    parser.add_argument("--langsmith-dataset", default=None,
                        help="nome del dataset su LangSmith (default: rag-eval-<nome del file>)")
    parser.add_argument("--experiment-prefix", default="rag-eval")
    parser.add_argument("--no-langsmith", action="store_true",
                        help="non usa LangSmith: solo tabella ed exit code")
    parser.add_argument("--judge-model", default=None,
                        help="default: env EVAL_JUDGE_MODEL, altrimenti claude-sonnet-5-5")
    return parser


def _print_table(metrics: dict[str, float], thresholds: dict[str, float]) -> None:
    print("\n" + "=" * 55)
    print(f"{'Metric':<30} {'Score':>8}  {'Threshold':>9}  {'Status':>6}")
    print("-" * 55)
    for metric, value in metrics.items():
        threshold = thresholds.get(metric, 0.0)
        passed = value >= threshold - THRESHOLD_TOLERANCE
        status = "PASS" if passed else "FAIL"
        print(f"{metric:<30} {value:>8.4f}  {threshold:>9.4f}  {status:>6}")
    print("=" * 55 + "\n")


async def main(args: argparse.Namespace) -> int:
    use_langsmith = not args.no_langsmith
    if use_langsmith:
        # config.env viene caricato all'import di eval.evaluator, quindi qui l'ambiente è completo
        config_problems = configuration_problems(os.environ)
        for problem in config_problems:
            print(f"ERRORE: {problem}", file=sys.stderr)
        if config_problems:
            return 2

    print(f"Loading dataset from: {args.dataset}")
    dataset = load_dataset(args.dataset, sample=args.sample)
    dataset_name = args.langsmith_dataset or f"rag-eval-{os.path.splitext(os.path.basename(args.dataset))[0]}"

    client = None
    if use_langsmith:
        from langsmith import Client

        client = Client()
        # il dataset completo, non solo il campione: l'esperimento userà le domande eseguite
        created, updated = sync_dataset(client, dataset_name, load_dataset(args.dataset))
        print(f"LangSmith dataset '{dataset_name}': {created} domande create, {updated} aggiornate")

    print(f"Loaded {len(dataset)} rows. Querying RAG at {args.target} ...")
    rows = await run_batch(dataset, base_url=args.target, concurrency=args.concurrency)
    if not rows:
        print("ERROR: no successful responses from RAG — aborting.", file=sys.stderr)
        return 1

    print(f"Received {len(rows)} responses. Running RAGAS evaluation ...")
    ragas_dataset = build_ragas_dataset(rows)
    metrics, per_question = evaluate_with_ragas(ragas_dataset, llm_judge=args.judge_model)

    thresholds = {
        "faithfulness": args.min_faithfulness,
        "context_precision": args.min_context_precision,
        "context_recall": args.min_context_recall,
        "answer_relevancy": args.min_answer_relevancy,
    }
    _print_table(metrics, thresholds)
    print(latency_summary(rows))

    problems = find_problems(metrics, thresholds, expected=len(dataset), received=len(rows))
    if use_langsmith:
        try:
            experiment = log_experiment(
                client, dataset_name, rows, per_question,
                metadata=run_metadata(judge_model_name(args.judge_model), args.target, len(rows)),
                prefix=args.experiment_prefix,
            )
            print(f"LangSmith esperimento: {experiment} (dataset '{dataset_name}')")
        except Exception as exc:
            problems.append(f"salvataggio su LangSmith fallito: {exc}")
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    args = _build_parser().parse_args()
    sys.exit(asyncio.run(main(args)))
