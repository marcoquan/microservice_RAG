import asyncio
import threading

from src.common.agents.threaded_semantic_cache import ThreadedRedisSemanticCache


def test_cache_write_does_not_run_on_event_loop_thread(monkeypatch):
    cache = object.__new__(ThreadedRedisSemanticCache)  # niente connessione a Redis
    seen = {}

    def update(self, prompt, llm_string, return_val):
        seen.update(thread=threading.get_ident(), args=(prompt, llm_string, return_val))

    monkeypatch.setattr(ThreadedRedisSemanticCache, "update", update)

    async def run():
        await cache.aupdate("domanda", "llm", [])
        return threading.get_ident()

    loop_thread = asyncio.run(run())
    assert seen["args"] == ("domanda", "llm", [])
    assert seen["thread"] != loop_thread
