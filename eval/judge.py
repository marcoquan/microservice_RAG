"""LLM che RAGAS usa come giudice."""
import os

import eval._ragas_compat  # noqa: F401 — prima di qualsiasi import di ragas

DEFAULT_JUDGE_MODEL = "claude-sonnet-5-5"


def judge_model_name(explicit: str | None) -> str:
    """Volutamente indipendente da ANTHROPIC_MODEL: chi genera non deve valutarsi da sé."""
    return explicit or os.environ.get("EVAL_JUDGE_MODEL") or DEFAULT_JUDGE_MODEL


def build_judge(model: str, api_key: str | None):
    from langchain_anthropic import ChatAnthropic
    from ragas.llms import LangchainLLMWrapper

    llm = ChatAnthropic(
        model=model,
        api_key=api_key,
        max_tokens=8192,
        # se il modello rifiuta una richiesta, l'API la riesegue su un modello di ripiego
        betas=["server-side-fallback-2026-07-01"],
        model_kwargs={"fallbacks": "default"},
    )
    # RAGAS imposterebbe temperature, che i modelli Claude recenti rifiutano con un 400
    return LangchainLLMWrapper(llm, bypass_temperature=True)
