import contextlib

from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableConfig
from langchain_core.globals import set_llm_cache
from langsmith import Client

from src.common.core import service
from src.common.services import _Service
from src.common.embeddings import EmbeddingProvider
from src.common.embeddings.naming import model_scoped_name
from src.common.embeddings.sync_langchain_embeddings import SyncLangchainEmbeddings
from src.common.agents.cache_hit_callback import CacheHitCallbackHandler
from src.common.agents.threaded_semantic_cache import ThreadedRedisSemanticCache
from src.common.configs.anthropic_config import settings as anthropic_settings
from src.common.configs.embedding_config import settings as embedding_settings
from src.common.configs.langsmith_config import settings as langsmith_settings
from src.common.configs.redis_config import settings as redis_settings


@service
class ClaudeAgent(_Service):

    def __init__(self, embedder: EmbeddingProvider) -> None:
        self._chain = None
        self._embedder = embedder

    async def post_construct(self) -> None:
        if redis_settings.cache_enable:
            lc_embeddings = SyncLangchainEmbeddings(provider=self._embedder)
            cache = ThreadedRedisSemanticCache(
                redis_url=redis_settings.redis_url,
                embeddings=lc_embeddings,
                distance_threshold=redis_settings.score_threshold,
                name=model_scoped_name("llmcache", embedding_settings.model),
            )
            set_llm_cache(cache)
            self.logger.info(
                "Redis semantic cache attivata (host=%s, score_threshold=%.2f).",
                redis_settings.host,
                redis_settings.score_threshold,
            )

        llm = ChatAnthropic(
            api_key=anthropic_settings.api_key,
            model=anthropic_settings.model,
            max_tokens=anthropic_settings.max_tokens,
        )
        from langchain_core.prompts import ChatPromptTemplate

        prompt = ChatPromptTemplate.from_messages([
            ("system", (
                "You are an expert assistant. You must ALWAYS answer in English, "
                "regardless of the language used in the user's question.\n"
                "Answer using ONLY the provided context. "
                "Do not use introductory filler phrases like 'Based on the context', 'According to the document', or 'The answer is'.\n"
                "Crucially, formulate your response as a complete, standalone sentence that incorporates the subject of the question. "
                "Never provide single-word or overly short answers (e.g., do not just say '6 days').\n"
                "If the exact answer is not contained within the context, explicitly say 'I don't know'."
            )),
            ("human", "Context:\n{context}\n\nQuestion: {question}"),
        ])
        self._chain = prompt | llm | StrOutputParser()
        self.logger.info("ClaudeAgent pronto (model=%s).", anthropic_settings.model)

    async def shutdown(self) -> None:
        self._chain = None

    @_Service._log_and_handle_errors
    async def generate_answer(self, question: str, context_chunks: list[str]) -> str:
        context = "\n\n".join(context_chunks)
        handler = CacheHitCallbackHandler()
        run_config = RunnableConfig(
            run_name=langsmith_settings.run_name,
            tags=langsmith_settings.tags,
            callbacks=[handler],
        )
        answer = await self._chain.ainvoke(
            {"context": context, "question": question},
            config=run_config,
        )
        if langsmith_settings.tracing_v2 and handler.root_run_id is not None:
            with contextlib.suppress(Exception):
                outcome = "cache-hit" if handler.cache_hit else "cache-miss"
                Client().update_run(
                    run_id=handler.root_run_id,
                    tags=[*langsmith_settings.tags, outcome],
                    extra={"metadata": {"cache_hit": handler.cache_hit}},
                )
        return answer
