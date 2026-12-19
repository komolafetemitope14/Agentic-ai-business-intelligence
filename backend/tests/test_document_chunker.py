import hashlib

import pytest
from transformers import AutoTokenizer

from backend.app.schemas.document import (
    DocumentPage,
    KnowledgeDocument,
)

from backend.app.services.rag.chunker import (
    DocumentChunker,
    DocumentChunkingError,
)


@pytest.fixture(scope="module")
def tokenizer():
    return AutoTokenizer.from_pretrained(
        DocumentChunker.DEFAULT_MODEL,
        use_fast=True,
        trust_remote_code=False,
        local_files_only=True,
    )


def create_document(text):
    return KnowledgeDocument(
        document_id=hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest(),
        filename="knowledge.txt",
        document_type="txt",
        file_size_bytes=len(
            text.encode("utf-8")
        ),
        page_count=1,
        pages=(
            DocumentPage(
                page_number=1,
                text=text,
            ),
        ),
    )


def test_short_document(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    document = create_document(
        "Revenue measures sales income."
    )

    chunks = chunker.chunk_document(document)

    assert len(chunks) == 1
    assert chunks[0].text == document.pages[0].text
    assert chunks[0].chunk_index == 0


def test_long_document(tokenizer):
    chunker = DocumentChunker(
        chunk_size=50,
        chunk_overlap=10,
        tokenizer=tokenizer,
    )

    document = create_document(
        "Revenue profit cost sales " * 100
    )

    chunks = chunker.chunk_document(document)

    assert len(chunks) > 1

    assert all(
        chunk.token_count <= 50
        for chunk in chunks
    )


def test_chunk_overlap(tokenizer):
    chunker = DocumentChunker(
        chunk_size=40,
        chunk_overlap=10,
        tokenizer=tokenizer,
    )

    document = create_document(
        "Revenue profit cost sales " * 50
    )

    chunks = chunker.chunk_document(document)

    assert len(chunks) > 1

    for previous, current in zip(
        chunks,
        chunks[1:],
    ):
        assert (
            previous.token_end
            - current.token_start
            == 10
        )


def test_no_overlap(tokenizer):
    chunker = DocumentChunker(
        chunk_size=40,
        chunk_overlap=0,
        tokenizer=tokenizer,
    )

    document = create_document(
        "Revenue profit cost sales " * 50
    )

    chunks = chunker.chunk_document(document)

    for previous, current in zip(
        chunks,
        chunks[1:],
    ):
        assert (
            previous.token_end
            == current.token_start
        )


def test_chunk_metadata(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    document = create_document(
        "Business revenue policy."
    )

    chunk = chunker.chunk_document(document)[0]

    assert chunk.document_id == document.document_id
    assert chunk.filename == document.filename
    assert chunk.document_type == "txt"
    assert chunk.page_number == 1
    assert len(chunk.chunk_id) == 64


def test_deterministic_chunk_ids(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    document = create_document(
        "Revenue profit cost sales " * 100
    )

    first = chunker.chunk_document(document)
    second = chunker.chunk_document(document)

    assert first == second


def test_unique_chunk_ids(tokenizer):
    chunker = DocumentChunker(
        chunk_size=40,
        chunk_overlap=10,
        tokenizer=tokenizer,
    )

    document = create_document(
        "Revenue profit cost sales " * 100
    )

    chunks = chunker.chunk_document(document)

    identifiers = {
        chunk.chunk_id
        for chunk in chunks
    }

    assert len(identifiers) == len(chunks)


def test_sequential_chunk_indexes(tokenizer):
    chunker = DocumentChunker(
        chunk_size=30,
        chunk_overlap=5,
        tokenizer=tokenizer,
    )

    document = create_document(
        "Revenue profit cost sales " * 100
    )

    chunks = chunker.chunk_document(document)

    assert [
        chunk.chunk_index
        for chunk in chunks
    ] == list(range(len(chunks)))


def test_model_sequence_limit(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    document = create_document(
        "Revenue profit cost sales " * 200
    )

    chunks = chunker.chunk_document(document)

    for chunk in chunks:
        token_ids = tokenizer.encode(
            chunk.text,
            add_special_tokens=True,
            truncation=False,
        )

        assert len(token_ids) <= 256


def test_preserve_original_text(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    text = "Revenue: 10,000. Profit Margin: 25%."

    document = create_document(text)

    chunk = chunker.chunk_document(document)[0]

    assert chunk.text == text


def test_pdf_page_metadata(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    document = KnowledgeDocument(
        document_id="a" * 64,
        filename="policy.pdf",
        document_type="pdf",
        file_size_bytes=100,
        page_count=3,
        pages=(
            DocumentPage(
                page_number=1,
                text="Revenue policy.",
            ),
            DocumentPage(
                page_number=3,
                text="Profit policy.",
            ),
        ),
    )

    chunks = chunker.chunk_document(document)

    assert len(chunks) == 2

    assert [
        chunk.page_number
        for chunk in chunks
    ] == [1, 3]


@pytest.mark.parametrize(
    "chunk_size",
    [0, -1, 255, 500],
)
def test_invalid_chunk_size(
    tokenizer,
    chunk_size,
):
    with pytest.raises(ValueError):
        DocumentChunker(
            chunk_size=chunk_size,
            tokenizer=tokenizer,
        )


@pytest.mark.parametrize(
    "overlap",
    [-1, 200, 300],
)
def test_invalid_overlap(
    tokenizer,
    overlap,
):
    with pytest.raises(ValueError):
        DocumentChunker(
            chunk_overlap=overlap,
            tokenizer=tokenizer,
        )


def test_chunk_count_limit(
    tokenizer,
    monkeypatch,
):
    chunker = DocumentChunker(
        chunk_size=20,
        chunk_overlap=5,
        tokenizer=tokenizer,
    )

    monkeypatch.setattr(
        chunker,
        "MAX_CHUNKS",
        1,
    )

    document = create_document(
        "Revenue profit cost sales " * 100
    )

    with pytest.raises(
        DocumentChunkingError,
        match="maximum chunk count",
    ):
        chunker.chunk_document(document)


def test_token_count_accuracy(tokenizer):
    chunker = DocumentChunker(
        tokenizer=tokenizer
    )

    document = create_document(
        "Profit margin measures profitability. " * 100
    )

    chunks = chunker.chunk_document(document)

    for chunk in chunks:
        expected = len(
            tokenizer.encode(
                chunk.text,
                add_special_tokens=False,
            )
        )

        assert chunk.token_count == expected
