from typing import Any, Optional
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult


class CacheHitCallbackHandler(BaseCallbackHandler):
    """Rileva, per una singola invocazione, se la risposta proviene dalla cache.
    Cache-hit ⇔ on_llm_end viene chiamato con llm_output assente (nessuna API call)."""

    def __init__(self) -> None:
        self._is_cached: bool = False
        self.root_run_id: Optional[UUID] = None

    def on_chain_start(
        self,
        serialized: dict[str, Any],
        inputs: dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        if parent_run_id is None and self.root_run_id is None:
            self.root_run_id = run_id

    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        parent_run_id: Optional[UUID] = None,
        **kwargs: Any,
    ) -> None:
        if not response.llm_output:
            self._is_cached = True

    @property
    def cache_hit(self) -> bool:
        return self._is_cached
