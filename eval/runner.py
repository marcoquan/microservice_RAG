import asyncio
import sys
import time

import httpx
from pydantic import BaseModel

from eval.dataset_io import GoldenRow
from eval.rag_client import query_rag


class EvalRow(BaseModel):
    question: str
    answer: str
    contexts: list[str]
    ground_truth: str
    reference_contexts: list[str] | None = None
    latency_seconds: float | None = None  # tempo di risposta di /query, attesa in coda inclusa


async def run_batch(
    dataset: list[GoldenRow],
    base_url: str,
    concurrency: int,
) -> list[EvalRow]:
    """Per ogni GoldenRow, chiama query_rag e costruisce un EvalRow.
    Le chiamate vengono fatte concorrentemente, rispettando il limite di concurrency.
    Le righe con errore HTTP vengono skippate con warning su stderr."""
    semaphore = asyncio.Semaphore(concurrency)
    results: list[EvalRow] = []

    async def _fetch(row: GoldenRow, client: httpx.AsyncClient) -> EvalRow | None:
        async with semaphore:
            try:
                started = time.perf_counter()
                rag_response = await query_rag(client, base_url, row.question)
                latency = time.perf_counter() - started
                return EvalRow(
                    question=row.question,
                    answer=rag_response.answer,
                    contexts=rag_response.sources,
                    ground_truth=row.ground_truth,
                    reference_contexts=row.reference_contexts,
                    latency_seconds=latency,
                )
            except (httpx.HTTPStatusError, httpx.TimeoutException) as exc:
                print(f"WARNING: skipping question '{row.question[:60]}': {exc}", file=sys.stderr)
                return None

    async with httpx.AsyncClient() as client:
        tasks = [_fetch(row, client) for row in dataset]
        for result in await asyncio.gather(*tasks):
            if result is not None:
                results.append(result)

    return results


def latency_summary(rows: list[EvalRow]) -> str:
    values = [r.latency_seconds for r in rows if r.latency_seconds is not None]
    if not values:
        return "Latenza /query: n/d"
    return f"Latenza /query: media {sum(values) / len(values):.1f} s, massima {max(values):.1f} s ({len(values)} domande)"
