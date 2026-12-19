from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from pydantic import ValidationError

from backend.app.core.config import Settings

from backend.app.schemas.embedding import (
    EmbeddingVector,
)

from backend.app.services.rag.embedding import (
    EmbeddingError,
    EmbeddingService,
)


@pytest.fixture
def mock_model():
    model = MagicMock()

    model.get_sentence_embedding_dimension.return_value = 384
    model.get_embedding_dimension.return_value = 384

    model.max_seq_length = 256

    model.tokenizer.return_value = {
        "input_ids": [[101, 1000, 102]]
    }

    vector = np.zeros(
        (1, 384),
        dtype=np.float32,
    )

    vector[0, 0] = 1.0

    model.encode.return_value = vector

    return model


@pytest.fixture
def service(mock_model):
    settings = Settings(
        embedding_device="cpu",
    )

    with patch(
        "backend.app.services.rag.embedding.SentenceTransformer",
        return_value=mock_model,
    ):
        yield EmbeddingService(settings=settings)


def test_embedding_generation(service):
    result = service.embed_texts(
        ["Total business revenue"]
    )

    assert result.count == 1
    assert result.dimensions == 384
    assert result.device == "cpu"
    assert len(result.vectors[0].values) == 384


def test_query_embedding(service):
    vector = service.embed_query(
        "What is total revenue?"
    )

    assert isinstance(vector, EmbeddingVector)


@pytest.mark.parametrize(
    "texts",
    [
        [],
        [""],
        ["   "],
        [None],
        [123],
        "invalid input",
        ["a" * 20001],
    ],
)
def test_invalid_embedding_inputs(service, texts):
    with pytest.raises(EmbeddingError):
        service.embed_texts(texts)


def test_model_reuse(service, mock_model):
    service.embed_query("Revenue")
    service.embed_query("Profit")

    mock_model.eval.assert_called_once()

    assert mock_model.encode.call_count == 2


def test_token_limit(service, mock_model):
    mock_model.tokenizer.return_value = {
        "input_ids": [[1] * 257]
    }

    with pytest.raises(EmbeddingError):
        service.embed_query("Long question")

    mock_model.encode.assert_not_called()


def test_invalid_embedding_shape(service, mock_model):
    mock_model.encode.return_value = np.zeros(
        (1, 100)
    )

    with pytest.raises(EmbeddingError):
        service.embed_query("Revenue")


def test_non_finite_embedding(service, mock_model):
    mock_model.encode.return_value = np.full(
        (1, 384),
        np.nan,
    )

    with pytest.raises(EmbeddingError):
        service.embed_query("Revenue")


def test_invalid_embedding_norm(service, mock_model):
    mock_model.encode.return_value = np.zeros(
        (1, 384)
    )

    with pytest.raises(EmbeddingError):
        service.embed_query("Revenue")


def test_invalid_vector_dimensions():
    with pytest.raises(ValidationError):
        EmbeddingVector(
            values=(1.0, 0.0)
        )


def test_model_failure(service, mock_model):
    mock_model.encode.side_effect = RuntimeError(
        "Simulated model failure"
    )

    with pytest.raises(EmbeddingError):
        service.embed_query("Revenue")
