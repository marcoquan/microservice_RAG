import asyncio

from langchain_redis import RedisSemanticCache


class ThreadedRedisSemanticCache(RedisSemanticCache):
    """RedisSemanticCache.aupdate calcola l'embedding in modo sincrono sull'event loop:
    con un modello locale bloccherebbe il server. Qui la scrittura gira in un thread."""

    async def aupdate(self, prompt: str, llm_string: str, return_val) -> None:
        await asyncio.to_thread(self.update, prompt, llm_string, return_val)
