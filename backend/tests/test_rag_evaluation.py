from statistics import mean

import pytest

from backend.app.core.config import (
    PROJECT_ROOT,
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


EVALUATION_CASES = (
    (
        "How is total revenue calculated?",
        "business_metrics.md",
    ),
    (
        "What is the formula for average order value?",
        "business_metrics.md",
    ),
    (
        "How do we calculate profit margin?",
        "business_metrics.md",
    ),
    (
        "What does the quantity column represent?",
        "sales_data_dictionary.txt",
    ),
    (
        "What does the order_id column identify?",
        "sales_data_dictionary.txt",
    ),
    (
        "What does the unit_price field mean?",
        "sales_data_dictionary.txt",
    ),
    (
        "Which regions are underperforming according "
        "to our business performance policy?",
        "performance_policy.md",
    ),
    (
        "What profit margin is classified as healthy?",
        "performance_policy.md",
    ),
    (
        "What revenue threshold defines a "
        "high-performing region?",
        "performance_policy.md",
    ),
    (
        "What should management investigate when "
        "a region is underperforming?",
        "performance_policy.md",
    ),
)


@pytest.fixture(scope="module")
def retrieval_service():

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
            PROJECT_ROOT
            / "data"
            / "samples"
            / "knowledge"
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


def test_retrieval_quality(retrieval_service):

    first_hits = []
    top_three_hits = []
    reciprocal_ranks = []
    latencies = []

    print("\n=== RAG RETRIEVAL EVALUATION ===")

    for question, expected in EVALUATION_CASES:

        result = retrieval_service.retrieve(
            question=question,
            top_k=3,
            score_threshold=0.25,
        )

        filenames = [
            match.filename
            for match in result.matches
        ]

        rank = (
            filenames.index(expected) + 1
            if expected in filenames
            else 0
        )

        first_hits.append(int(rank == 1))
        top_three_hits.append(int(rank > 0))

        reciprocal_ranks.append(
            1 / rank if rank else 0
        )

        latencies.append(result.latency_ms)

        print(f"\nQuestion: {question}")
        print(f"Expected: {expected}")
        print(f"Retrieved: {filenames}")
        print(f"Relevant rank: {rank}")
        print(
            f"Latency: {result.latency_ms:.3f} ms"
        )

    hit_at_one = mean(first_hits)
    hit_at_three = mean(top_three_hits)
    mrr = mean(reciprocal_ranks)

    print("\n=== EVALUATION SUMMARY ===")

    print(f"Questions: {len(EVALUATION_CASES)}")
    print(f"Hit@1: {hit_at_one:.2%}")
    print(f"Hit@3: {hit_at_three:.2%}")
    print(f"MRR: {mrr:.4f}")
    print(
        f"Mean latency: {mean(latencies):.3f} ms"
    )

    assert hit_at_one >= 0.60
    assert hit_at_three >= 0.80
    assert mrr >= 0.65


def test_llamaindex_retrieval(retrieval_service):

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


def test_knowledge_context(retrieval_service):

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
):

    retriever = BusinessKnowledgeRetriever(
        retrieval_service=retrieval_service,
        score_threshold=0.99,
    )

    builder = KnowledgeContextBuilder(
        retriever=retriever,
    )

    context = builder.build(
        "How do astronauts repair satellites "
        "in outer space?"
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

    settings = Settings(_env_file=None)

    assert settings.embedding_dimensions == 384

    monkeypatch.setenv(
        "EMBEDDING_DIMENSIONS",
        "768",
    )

    with pytest.raises(ValueError):
        Settings(_env_file=None)
