"""Compatibility shim: injects a stub langchain_community.chat_models.vertexai module.

ragas>=0.2 imports ChatVertexAI from that path unconditionally at module load time,
but langchain-community>=0.4 removed the module. The stub satisfies the import
without requiring google-cloud-aiplatform; we never instantiate ChatVertexAI since
we use ChatAnthropic as the judge LLM.
"""
import sys
import types


def _patch() -> None:
    mod_name = "langchain_community.chat_models.vertexai"
    if mod_name in sys.modules:
        return

    stub = types.ModuleType(mod_name)

    class ChatVertexAI:
        """Stub — never instantiated; satisfies ragas import."""

    stub.ChatVertexAI = ChatVertexAI
    sys.modules[mod_name] = stub


_patch()
