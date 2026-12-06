import asyncio

from eval import runner
from eval.dataset_io import GoldenRow
from eval.rag_client import RagResponse
from eval.runner import EvalRow, latency_summary, run_batch


def test_each_row_records_how_long_the_rag_took(monkeypatch):
    async def slow_rag(client, base_url, question):
        await asyncio.sleep(0.05)
        return RagResponse(answer="r", sources=[])

    monkeypatch.setattr(runner, "query_rag", slow_rag)
    rows = asyncio.run(run_batch([GoldenRow(question="Q?", ground_truth="A")], "http://x", concurrency=1))

    assert 0.05 <= rows[0].latency_seconds < 1.0


def test_latency_summary_reports_mean_and_max():
    rows = [EvalRow(question=str(i), answer="", contexts=[], ground_truth="", latency_seconds=s)
            for i, s in enumerate([2.0, 4.0, None])]
    assert latency_summary(rows) == "Latenza /query: media 3.0 s, massima 4.0 s (2 domande)"


def test_latency_summary_without_data():
    assert latency_summary([EvalRow(question="q", answer="", contexts=[], ground_truth="")]) == "Latenza /query: n/d"
