from collections.abc import Sequence
from threading import RLock
from time import perf_counter

import numpy as np

from sentence_transformers import (
    SentenceTransformer,
)

from backend.app.core.config import (
    Settings,
    get_settings,
)

from backend.app.schemas.embedding import (
    EmbeddingBatch,
    EmbeddingVector,
)

from backend.app.services.rag.device import (
    resolve_embedding_device,
)


class EmbeddingError(Exception):
    """Raised when embedding generation fails."""


class EmbeddingService:
    """Generate normalized local text embeddings."""

    MAX_BATCH_TEXTS = 1000

    MAX_TEXT_CHARACTERS = 20000

    def __init__(
        self,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self.device = resolve_embedding_device(
            self.settings.embedding_device
        )

        self._lock = RLock()

        self._model: SentenceTransformer | None = None

    def _get_model(self) -> SentenceTransformer:
        with self._lock:
            if self._model is not None:
                return self._model

            try:
                model = SentenceTransformer(
                    self.settings.embedding_model,
                    device=self.device.selected_device,
                    trust_remote_code=False,
                    local_files_only=(
                        self.settings
                        .embedding_local_files_only
                    ),
                )

                dimensions = (
                    model
                    .get_embedding_dimension()
                )

                if (
                    dimensions
                    != self.settings.embedding_dimensions
                ):
                    raise EmbeddingError(
                        "Unexpected embedding dimensions."
                    )

                model.eval()

                self._model = model

                return model

            except EmbeddingError:
                raise

            except Exception as error:
                raise EmbeddingError(
                    "Unable to initialize embedding model."
                ) from error

    def _validate_texts(
        self,
        texts: Sequence[str],
    ) -> list[str]:
        if isinstance(texts, (str, bytes)):
            raise EmbeddingError(
                "Expected a sequence of text strings."
            )

        if not texts:
            raise EmbeddingError(
                "No text was provided."
            )

        if len(texts) > self.MAX_BATCH_TEXTS:
            raise EmbeddingError(
                "Embedding batch exceeds the limit."
            )

        validated: list[str] = []

        for text in texts:
            if not isinstance(text, str):
                raise EmbeddingError(
                    "Embedding input must be text."
                )

            text = text.strip()

            if not text:
                raise EmbeddingError(
                    "Embedding text cannot be empty."
                )

            if len(text) > self.MAX_TEXT_CHARACTERS:
                raise EmbeddingError(
                    "Embedding text exceeds the limit."
                )

            validated.append(text)

        return validated

    def _validate_token_lengths(
        self,
        model: SentenceTransformer,
        texts: list[str],
    ) -> None:
        tokenized = model.tokenizer(
            texts,
            add_special_tokens=True,
            truncation=False,
            padding=False,
            verbose=False,
        )

        for token_ids in tokenized["input_ids"]:
            if len(token_ids) > model.max_seq_length:
                raise EmbeddingError(
                    "Embedding text exceeds the model "
                    "token limit."
                )

    def embed_texts(
        self,
        texts: Sequence[str],
    ) -> EmbeddingBatch:
        validated = self._validate_texts(texts)

        started = perf_counter()

        with self._lock:
            model = self._get_model()

            try:
                self._validate_token_lengths(
                    model,
                    validated,
                )

                embeddings = model.encode(
                    validated,
                    batch_size=(
                        self.settings.embedding_batch_size
                    ),
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )

                array = np.asarray(
                    embeddings,
                    dtype=np.float32,
                )

                expected_shape = (
                    len(validated),
                    self.settings.embedding_dimensions,
                )

                if array.shape != expected_shape:
                    raise EmbeddingError(
                        "Unexpected embedding output shape."
                    )

                if not np.isfinite(array).all():
                    raise EmbeddingError(
                        "Invalid numerical embedding values."
                    )

                vectors = tuple(
                    EmbeddingVector(
                        values=tuple(
                            float(value)
                            for value in row
                        )
                    )
                    for row in array
                )

            except EmbeddingError:
                raise

            except Exception as error:
                raise EmbeddingError(
                    "Embedding generation failed."
                ) from error

        latency_ms = (
            perf_counter() - started
        ) * 1000

        return EmbeddingBatch(
            model_name=self.settings.embedding_model,
            device=self.device.selected_device,
            dimensions=self.settings.embedding_dimensions,
            vectors=vectors,
            latency_ms=round(latency_ms, 3),
        )

    def embed_query(
        self,
        question: str,
    ) -> EmbeddingVector:
        result = self.embed_texts([question])

        return result.vectors[0]
