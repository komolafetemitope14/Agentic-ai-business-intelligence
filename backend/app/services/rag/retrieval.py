from time import perf_counter

from backend.app.core.config import (
    Settings,
    get_settings,
)

from backend.app.schemas.retrieval import (
    RetrievalResult,
)

from backend.app.services.rag.embedding import (
    EmbeddingError,
    EmbeddingService,
)

from backend.app.services.rag.vector_store import (
    VectorStoreError,
    VectorStoreService,
)


class RetrievalError(Exception):
    """Raised when semantic retrieval fails."""


class RetrievalService:
    """Retrieve relevant business knowledge."""

    MAX_QUESTION_LENGTH = 2000

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: VectorStoreService,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self.embedding_service = embedding_service

        self.vector_store = vector_store

    def retrieve(
        self,
        question: str,
        top_k: int | None = None,
        score_threshold: float | None = None,
    ) -> RetrievalResult:
        if not isinstance(question, str):
            raise RetrievalError(
                "Question must be text."
            )

        question = question.strip()

        if not question:
            raise RetrievalError(
                "Question cannot be empty."
            )

        if len(question) > self.MAX_QUESTION_LENGTH:
            raise RetrievalError(
                "Question exceeds the length limit."
            )

        limit = (
            self.settings.retrieval_top_k
            if top_k is None
            else top_k
        )

        threshold = (
            self.settings.retrieval_score_threshold
            if score_threshold is None
            else score_threshold
        )

        if (
            type(limit) is not int
            or not 1 <= limit <= 20
        ):
            raise RetrievalError(
                "Invalid retrieval result limit."
            )

        if (
            isinstance(threshold, bool)
            or not isinstance(
                threshold,
                (int, float),
            )
            or not 0.0 <= threshold <= 1.0
        ):
            raise RetrievalError(
                "Invalid similarity threshold."
            )

        started = perf_counter()

        try:
            vector = (
                self.embedding_service
                .embed_query(question)
            )

            matches = self.vector_store.search(
                vector=vector,
                top_k=limit,
                score_threshold=float(threshold),
            )

        except (
            EmbeddingError,
            VectorStoreError,
        ) as error:
            raise RetrievalError(
                "Unable to retrieve business knowledge."
            ) from error

        latency_ms = (
            perf_counter() - started
        ) * 1000

        return RetrievalResult(
            question=question,
            matches=matches,
            top_k=limit,
            score_threshold=float(threshold),
            latency_ms=round(latency_ms, 3),
        )
