from functools import lru_cache
from threading import RLock

from backend.app.schemas.knowledge import (
    KnowledgeContext,
)

from backend.app.services.rag.embedding import (
    EmbeddingService,
)

from backend.app.services.rag.vector_store import (
    VectorStoreService,
)

from backend.app.services.rag.retrieval import (
    RetrievalService,
)

from backend.app.services.rag.llama_retriever import (
    BusinessKnowledgeRetriever,
)

from backend.app.services.rag.context_builder import (
    KnowledgeContextBuilder,
)


class KnowledgeRuntimeError(Exception):
    """Represent runtime knowledge retrieval failures."""


_runtime_lock = RLock()


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Reuse the embedding model within the process."""

    return EmbeddingService()


def retrieve_knowledge(
    question: str,
) -> KnowledgeContext:
    """Retrieve business knowledge for an analysis."""

    try:

        with _runtime_lock:

            embedding = get_embedding_service()

            with VectorStoreService() as store:

                retrieval = RetrievalService(
                    embedding_service=embedding,
                    vector_store=store,
                )

                retriever = BusinessKnowledgeRetriever(
                    retrieval_service=retrieval,
                )

                builder = KnowledgeContextBuilder(
                    retriever=retriever,
                )

                return builder.build(question)

    except Exception as error:

        raise KnowledgeRuntimeError(
            "Business knowledge is unavailable."
        ) from error
