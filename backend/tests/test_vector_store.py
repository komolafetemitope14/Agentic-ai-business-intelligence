from types import SimpleNamespace

import pytest

from backend.app.core.config import Settings

from backend.app.schemas.embedding import (
    EmbeddingBatch,
    EmbeddingVector,
)

from backend.app.services.rag.vector_store import (
    VectorStoreError,
    VectorStoreService,
)


@pytest.fixture
def settings():
    return Settings(
        embedding_device="cpu",
        qdrant_collection_name="test_knowledge",
    )


@pytest.fixture
def chunks():
    return [
        SimpleNamespace(
            chunk_id="revenue-chunk",
            document_id="revenue-document",
            filename="revenue.md",
            page_number=1,
            chunk_index=0,
            text="Revenue represents business income.",
        ),
        SimpleNamespace(
            chunk_id="inventory-chunk",
            document_id="inventory-document",
            filename="inventory.md",
            page_number=1,
            chunk_index=0,
            text="Inventory represents available stock.",
        ),
    ]


@pytest.fixture
def batch(settings):
    first = EmbeddingVector(
        values=(1.0,) + (0.0,) * 383
    )

    second = EmbeddingVector(
        values=(0.0, 1.0) + (0.0,) * 382
    )

    return EmbeddingBatch(
        model_name=settings.embedding_model,
        device="cpu",
        vectors=(first, second),
        latency_ms=1.0,
    )


@pytest.fixture
def store(settings):
    with VectorStoreService(
        settings=settings,
        storage_path=":memory:",
    ) as database:
        yield database


def test_empty_collection(store):
    assert store.count() == 0


def test_store_embeddings(store, chunks, batch):
    assert store.upsert_chunks(chunks, batch) == 2

    assert store.count() == 2


def test_duplicate_prevention(store, chunks, batch):
    store.upsert_chunks(chunks, batch)
    store.upsert_chunks(chunks, batch)

    assert store.count() == 2


def test_semantic_search(store, chunks, batch):
    store.upsert_chunks(chunks, batch)

    matches = store.search(
        batch.vectors[0],
        top_k=1,
    )

    assert len(matches) == 1
    assert matches[0].filename == "revenue.md"
    assert matches[0].score == pytest.approx(1.0)


def test_source_metadata(store, chunks, batch):
    store.upsert_chunks(chunks, batch)

    match = store.search(
        batch.vectors[0],
        top_k=1,
    )[0]

    assert match.chunk_id == chunks[0].chunk_id
    assert match.document_id == chunks[0].document_id
    assert match.page_number == 1
    assert match.chunk_index == 0
    assert match.text == chunks[0].text


def test_threshold_filter(store, chunks, batch):
    store.upsert_chunks(chunks, batch)

    query = EmbeddingVector(
        values=(0.0, 0.0, 1.0) + (0.0,) * 381
    )

    assert store.search(
        query,
        score_threshold=0.5,
    ) == ()


def test_empty_batch_rejected(store, batch):
    with pytest.raises(VectorStoreError):
        store.upsert_chunks([], batch)


def test_mismatched_counts(store, chunks, batch):
    with pytest.raises(VectorStoreError):
        store.upsert_chunks(chunks[:1], batch)


def test_duplicate_chunk_ids(store, chunks, batch):
    with pytest.raises(VectorStoreError):
        store.upsert_chunks(
            [chunks[0], chunks[0]],
            batch,
        )


def test_incompatible_model(store, chunks, batch):
    incompatible = batch.model_copy(
        update={"model_name": "different-model"}
    )

    with pytest.raises(VectorStoreError):
        store.upsert_chunks(
            chunks,
            incompatible,
        )


@pytest.mark.parametrize(
    "limit",
    [0, -1, 21, True],
)
def test_invalid_result_limit(store, batch, limit):
    with pytest.raises(VectorStoreError):
        store.search(
            batch.vectors[0],
            top_k=limit,
        )


@pytest.mark.parametrize(
    "threshold",
    [-0.1, 1.1, float("nan")],
)
def test_invalid_threshold(store, batch, threshold):
    with pytest.raises(VectorStoreError):
        store.search(
            batch.vectors[0],
            score_threshold=threshold,
        )


def test_persistent_storage(
    settings,
    chunks,
    batch,
    tmp_path,
):
    path = tmp_path / "qdrant"

    with VectorStoreService(
        settings=settings,
        storage_path=path,
    ) as database:
        database.upsert_chunks(chunks, batch)

    with VectorStoreService(
        settings=settings,
        storage_path=path,
    ) as database:
        assert database.count() == 2

        matches = database.search(
            batch.vectors[0],
            top_k=1,
        )

        assert matches[0].filename == "revenue.md"


def test_closed_storage(store):
    store.close()

    with pytest.raises(VectorStoreError):
        store.count()
