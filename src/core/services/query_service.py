from src.common.core import service
from src.common.services import _Service
from src.common.agents.claude_agent import ClaudeAgent
from src.common.embeddings.embedding_provider import EmbeddingProvider
from src.core.models.query_model import QueryModel
from src.core.repositories.vector_store_repository import VectorStoreRepository


@service
class QueryService(_Service):

    def __init__(
        self,
        embedder: EmbeddingProvider,
        repository: VectorStoreRepository,
        agent: ClaudeAgent,
    ) -> None:
        self.embedder = embedder
        self.repository = repository
        self.agent = agent

    @_Service._log_and_handle_errors
    async def answer(self, model: QueryModel, top_k: int = 5) -> QueryModel:
        query_vec = await self.embedder.embed_query(model.question)
        chunks = await self.repository.search(query_vec, top_k=top_k)
        context = [c.text for c in chunks]
        model.answer = await self.agent.generate_answer(model.question, context)
        model.sources = context
        return model
