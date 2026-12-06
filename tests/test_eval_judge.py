import asyncio

import pytest

import eval._ragas_compat  # noqa: F401 — prima di qualsiasi import di ragas

pytest.importorskip("ragas", reason="serve il gruppo eval: uv run --group eval ...")

from langchain_anthropic import ChatAnthropic  # noqa: E402
from langchain_core.outputs import Generation, LLMResult  # noqa: E402
from langchain_core.prompt_values import StringPromptValue  # noqa: E402

from eval.judge import build_judge, judge_model_name  # noqa: E402


def test_default_judge_is_sonnet_and_ignores_app_model(monkeypatch):
    monkeypatch.delenv("EVAL_JUDGE_MODEL", raising=False)
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
    assert judge_model_name(None) == "claude-sonnet-5-5"


def test_judge_can_be_overridden(monkeypatch):
    monkeypatch.setenv("EVAL_JUDGE_MODEL", "da-env")
    assert judge_model_name(None) == "da-env"
    assert judge_model_name("da-cli") == "da-cli"


def test_judge_request_has_no_temperature_and_enables_fallbacks(monkeypatch):
    payloads = []

    async def fake(self, prompts=None, **kwargs):
        payloads.append(self._get_request_payload([("human", "x")]))
        return LLMResult(generations=[[Generation(text="ok")]])

    monkeypatch.setattr(ChatAnthropic, "agenerate_prompt", fake)
    judge = build_judge("claude-sonnet-5-5", api_key="fittizia")

    asyncio.run(judge.agenerate_text(StringPromptValue(text="x")))

    assert "temperature" not in payloads[0]
    assert payloads[0]["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in payloads[0]["betas"]
