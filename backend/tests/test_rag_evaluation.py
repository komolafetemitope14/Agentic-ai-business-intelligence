import pytest

from backend.app.core.config import (
    Settings,
)

from backend.app.services.rag.embedding import (
    EmbeddingService,
)

from backend.app.services.rag.vector_store import (
    VectorStoreService,
)

from backend.app.services.rag.indexer import (
    KnowledgeIndexer,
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

from backend.evaluation.benchmark import (
    load_benchmark,
)

from backend.evaluation.rag_evaluator import (
    RAGEvaluator,
    summarize_retrieval,
)


@pytest.fixture(scope="module")
def benchmark():

    return load_benchmark()


@pytest.fixture(scope="module")
def retrieval_service(benchmark):

    settings = Settings(
        _env_file=None,
        embedding_device="cpu",
        embedding_local_files_only=True,
    )

    embedding = EmbeddingService(
        settings=settings
    )

    with VectorStoreService(
        settings=settings,
        storage_path=":memory:",
    ) as store:

        indexer = KnowledgeIndexer(
            embedding_service=embedding,
            vector_store=store,
        )

        result = indexer.index_directory(
            benchmark.knowledge_path
        )

        assert result.document_count == 3

        assert result.chunk_count > 0

        assert (
            result.stored_vectors
            == result.chunk_count
        )

        yield RetrievalService(
            embedding_service=embedding,
            vector_store=store,
            settings=settings,
        )


def test_retrieval_quality(
    retrieval_service,
    benchmark,
):

    evaluator = RAGEvaluator(
        retrieval_service
    )

    results = evaluator.evaluate_all(
        benchmark.retrieval_cases
    )

    summary = summarize_retrieval(
        results
    )

    print("\n=== RAG EVALUATION SUMMARY ===")

    for name, value in summary.items():

        print(f"{name}: {value}")

    assert summary["retrieval_cases"] == 10

    assert summary["abstention_cases"] == 1

    assert summary["error_cases"] == 0

    # Preserve the original regression thresholds.
    assert summary["hit_at_1"] >= 0.60

    assert summary["hit_at_3"] >= 0.80

    assert summary["mrr_at_k"] >= 0.65

    assert summary["abstention_accuracy"] == 1.0


def test_llamaindex_retrieval(
    retrieval_service,
):

    retriever = BusinessKnowledgeRetriever(
        retrieval_service=retrieval_service,
    )

    nodes = retriever.retrieve(
        "Which regions are underperforming "
        "according to our business policy?"
    )

    assert nodes

    assert any(
        node.node.metadata["filename"]
        == "performance_policy.md"
        for node in nodes
    )

    assert all(
        node.score is not None
        for node in nodes
    )


def test_knowledge_context(
    retrieval_service,
):

    retriever = BusinessKnowledgeRetriever(
        retrieval_service=retrieval_service,
    )

    builder = KnowledgeContextBuilder(
        retriever=retriever,
    )

    context = builder.build(
        "Which regions are underperforming "
        "according to our business policy?"
    )

    assert context.status == "available"

    assert context.sources

    assert len(context.context) <= 12000

    source_ids = [
        source.source_id
        for source in context.sources
    ]

    assert len(source_ids) == len(set(source_ids))

    assert any(
        source.filename == "performance_policy.md"
        and "5000" in source.excerpt.replace(",", "")
        for source in context.sources
    )


def test_strict_threshold_abstention(
    retrieval_service,
    benchmark,
):

    case = next(
        case
        for case in benchmark.retrieval_cases
        if case.expect_abstention
    )

    retriever = BusinessKnowledgeRetriever(
        retrieval_service=retrieval_service,
        score_threshold=case.score_threshold,
    )

    builder = KnowledgeContextBuilder(
        retriever=retriever,
    )

    context = builder.build(
        case.question
    )

    assert context.status == "no_matches"

    assert not context.sources

    assert not context.context


def test_embedding_dimension_environment(
    monkeypatch,
):

    monkeypatch.setenv(
        "EMBEDDING_DIMENSIONS",
        "384",
    )

    settings = Settings(
        _env_file=None
    )

    assert settings.embedding_dimensions == 384

    monkeypatch.setenv(
        "EMBEDDING_DIMENSIONS",
        "768",
    )

    with pytest.raises(ValueError):

        Settings(
            _env_file=None
        )
