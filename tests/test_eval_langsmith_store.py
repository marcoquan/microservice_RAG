import math
from types import SimpleNamespace

from eval.dataset_io import GoldenRow
from eval.langsmith_store import example_id, log_experiment, run_metadata, sync_dataset
from eval.runner import EvalRow


class FakeLangSmith:
    """Doppio di langsmith.Client: tiene i dati in memoria e simula evaluate()."""

    def __init__(self):
        self.datasets, self.examples = {}, {}
        self.created, self.updated, self.evaluate_calls = [], [], []

    def has_dataset(self, *, dataset_name):
        return dataset_name in self.datasets

    def create_dataset(self, dataset_name, **kwargs):
        self.datasets[dataset_name] = kwargs
        self.examples[dataset_name] = {}

    def list_examples(self, *, dataset_name):
        return list(self.examples[dataset_name].values())

    def create_examples(self, *, dataset_name, examples):
        for e in examples:
            self.examples[dataset_name][e["id"]] = SimpleNamespace(**e)
        self.created.extend(e["id"] for e in examples)

    def update_examples(self, *, dataset_name, updates):
        for u in updates:
            self.examples[dataset_name][u["id"]] = SimpleNamespace(**u)
        self.updated.extend(u["id"] for u in updates)

    def evaluate(self, target, *, data, evaluators, **kwargs):
        feedback = {}
        for example in data:
            outputs = target(example.inputs)
            for evaluator in evaluators:
                result = evaluator(example.inputs, outputs)
                feedback[(example.inputs["question"], result["key"])] = result["score"]
        self.evaluate_calls.append({"data": list(data), "feedback": feedback, **kwargs})
        return SimpleNamespace(experiment_name="exp-1")


GOLDEN = [GoldenRow(question="Q1?", ground_truth="A1"), GoldenRow(question="Q2?", ground_truth="A2")]


def test_example_id_is_stable_and_distinct():
    assert example_id("Q1?") == example_id("Q1?") != example_id("Q2?")


def test_sync_creates_dataset_and_examples_once():
    client = FakeLangSmith()
    sync_dataset(client, "golden", GOLDEN)
    sync_dataset(client, "golden", GOLDEN)
    assert len(client.created) == 2 and client.updated == []


def test_sync_updates_only_changed_ground_truth():
    client = FakeLangSmith()
    sync_dataset(client, "golden", GOLDEN)
    sync_dataset(client, "golden", [GOLDEN[0], GoldenRow(question="Q2?", ground_truth="NUOVA")])
    assert client.updated == [str(example_id("Q2?"))]
    assert client.examples["golden"][str(example_id("Q2?"))].outputs == {"ground_truth": "NUOVA"}


def test_experiment_records_per_question_scores_and_precomputed_answers():
    client = FakeLangSmith()
    sync_dataset(client, "golden", GOLDEN)
    rows = [
        EvalRow(question="Q1?", answer="r1", contexts=["c1"], ground_truth="A1", latency_seconds=1.5),
        EvalRow(question="Q2?", answer="r2", contexts=["c2"], ground_truth="A2"),
    ]
    scores = {"faithfulness": [1.0, 0.25], "answer_relevancy": [0.9, math.nan]}

    name = log_experiment(client, "golden", rows, scores, metadata={"judge": "j"}, prefix="rag")

    call = client.evaluate_calls[0]
    assert name == "exp-1" and call["metadata"] == {"judge": "j"} and call["experiment_prefix"] == "rag"
    assert call["feedback"][("Q1?", "faithfulness")] == 1.0
    assert call["feedback"][("Q2?", "faithfulness")] == 0.25
    assert call["feedback"][("Q2?", "answer_relevancy")] is None  # nan non diventa un punteggio
    assert call["feedback"][("Q1?", "latency_seconds")] == 1.5
    assert call["feedback"][("Q2?", "latency_seconds")] is None  # latenza non misurata


def test_experiment_covers_only_the_questions_that_were_run():
    client = FakeLangSmith()
    sync_dataset(client, "golden", GOLDEN)
    rows = [EvalRow(question="Q2?", answer="r2", contexts=[], ground_truth="A2")]

    log_experiment(client, "golden", rows, {"faithfulness": [0.5]}, metadata={}, prefix="rag")

    assert [e.inputs["question"] for e in client.evaluate_calls[0]["data"]] == ["Q2?"]


def test_run_metadata_records_what_is_needed_to_compare_runs(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "BAAI/bge-m3")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("REDIS_SCORE_THRESHOLD", "0.01")
    meta = run_metadata(judge_model="claude-sonnet-5-5", target="http://x", questions=17)
    assert meta == {"judge_model": "claude-sonnet-5-5", "embedding_model": "BAAI/bge-m3",
                    "app_model": "claude-haiku-5-5", "cache_score_threshold": "0.01",
                    "target": "http://x", "questions": 17}


def test_configuration_problems_when_tracing_off_or_key_missing():
    from eval.langsmith_store import configuration_problems
    assert configuration_problems({"LANGCHAIN_TRACING_V2": "true", "LANGCHAIN_API_KEY": "k"}) == []
    assert len(configuration_problems({"LANGCHAIN_TRACING_V2": "false", "LANGCHAIN_API_KEY": "k"})) == 1
    assert len(configuration_problems({"LANGCHAIN_TRACING_V2": "true"})) == 1
    assert len(configuration_problems({})) == 2
