from unittest.mock import MagicMock

import pytest

from backend.app.core.config import Settings

from backend.app.schemas.embedding import (
    EmbeddingVector,
)

from backend.app.schemas.retrieval import (
    RetrievedChunk,
)

from backend.app.services.rag.embedding import (
    EmbeddingError,
)

from backend.app.services.rag.vector_store import (
    VectorStoreError,
)

from backend.app.services.rag.retrieval import (
    RetrievalError,
    RetrievalService,
)


@pytest.fixture
def embedding():
    service = MagicMock()

    service.embed_query.return_value = EmbeddingVector(
        values=(1.0,) + (0.0,) * 383
    )

    return service


@pytest.fixture
def store():
    service = MagicMock()

    service.search.return_value = (
        RetrievedChunk(
            chunk_id="chunk-1",
            document_id="document-1",
            filename="performance_policy.md",
            page_number=1,
            chunk_index=0,
            text="A healthy profit margin is at least 20 percent and below 30 percent.",
            score=0.85,
        ),
    )

    return service


@pytest.fixture
def retrieval(embedding, store):
    return RetrievalService(
        embedding_service=embedding,
        vector_store=store,
        settings=Settings(
            retrieval_top_k=3,
            retrieval_score_threshold=0.25,
        ),
    )


def test_retrieve_knowledge(retrieval):
    result = retrieval.retrieve(
        "What is a healthy profit margin?"
    )

    assert result.count == 1
    assert result.matches[0].score == 0.85
    assert result.matches[0].filename == (
        "performance_policy.md"
    )


def test_question_normalization(retrieval, embedding):
    result = retrieval.retrieve("  Revenue  ")

    assert result.question == "Revenue"

    embedding.embed_query.assert_called_once_with(
        "Revenue"
    )


def test_default_configuration(retrieval, store):
    result = retrieval.retrieve("Revenue")

    assert result.top_k == 3
    assert result.score_threshold == 0.25

    assert store.search.call_args.kwargs["top_k"] == 3


def test_custom_configuration(retrieval, store):
    result = retrieval.retrieve(
        "Revenue",
        top_k=5,
        score_threshold=0.7,
    )

    assert result.top_k == 5
    assert result.score_threshold == 0.7

    assert store.search.call_args.kwargs["top_k"] == 5

    assert (
        store.search.call_args.kwargs["score_threshold"]
        == 0.7
    )


def test_no_matches(retrieval, store):
    store.search.return_value = ()

    result = retrieval.retrieve("Unknown subject")

    assert result.count == 0
    assert result.matches == ()


@pytest.mark.parametrize(
    "question",
    ["", "   ", None, 123, "a" * 2001],
)
def test_invalid_questions(retrieval, question):
    with pytest.raises(RetrievalError):
        retrieval.retrieve(question)


@pytest.mark.parametrize(
    "limit",
    [0, -1, 21, True],
)
def test_invalid_top_k(retrieval, limit):
    with pytest.raises(RetrievalError):
        retrieval.retrieve(
            "Revenue",
            top_k=limit,
        )


@pytest.mark.parametrize(
    "threshold",
    [-0.1, 1.1, True, "invalid", float("nan")],
)
def test_invalid_threshold(retrieval, threshold):
    with pytest.raises(RetrievalError):
        retrieval.retrieve(
            "Revenue",
            score_threshold=threshold,
        )


def test_embedding_failure(retrieval, embedding):
    embedding.embed_query.side_effect = EmbeddingError(
        "Model unavailable"
    )

    with pytest.raises(RetrievalError):
        retrieval.retrieve("Revenue")


def test_vector_store_failure(retrieval, store):
    store.search.side_effect = VectorStoreError(
        "Storage unavailable"
    )

    with pytest.raises(RetrievalError):
        retrieval.retrieve("Revenue")


def test_retrieval_latency(retrieval):
    result = retrieval.retrieve("Revenue")

    assert result.latency_ms >= 0
