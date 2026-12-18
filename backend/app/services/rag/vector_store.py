from pathlib import Path
from threading import RLock
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from backend.app.core.config import (
    Settings,
    get_settings,
)

from backend.app.schemas.embedding import (
    EmbeddingBatch,
    EmbeddingVector,
)

from backend.app.schemas.retrieval import (
    RetrievedChunk,
)


class VectorStoreError(Exception):
    """Raised when a vector database operation fails."""


class VectorStoreService:
    """Persistent local Qdrant vector storage."""

    def __init__(
        self,
        settings: Settings | None = None,
        storage_path: str | Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self.collection_name = (
            self.settings.qdrant_collection_name
        )

        self.storage_path = (
            storage_path
            if storage_path is not None
            else self.settings.qdrant_storage_path
        )

        self._lock = RLock()

        self._closed = False

        try:
            if str(self.storage_path) == ":memory:":
                self._client = QdrantClient(":memory:")

            else:
                path = Path(self.storage_path)

                path.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                self._client = QdrantClient(
                    path=str(path)
                )

        except Exception as error:
            raise VectorStoreError(
                "Unable to initialize vector storage."
            ) from error

        try:
            self._ensure_collection()

        except Exception:
            self.close()
            raise

    def _ensure_open(self) -> None:
        if self._closed:
            raise VectorStoreError(
                "Vector storage is closed."
            )

    def _ensure_collection(self) -> None:
        try:
            if not self._client.collection_exists(
                self.collection_name
            ):
                self._client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=models.VectorParams(
                        size=(
                            self.settings
                            .embedding_dimensions
                        ),
                        distance=models.Distance.COSINE,
                    ),
                )

            information = self._client.get_collection(
                self.collection_name
            )

            configuration = (
                information.config.params.vectors
            )

            if not isinstance(
                configuration,
                models.VectorParams,
            ):
                raise VectorStoreError(
                    "Unsupported vector configuration."
                )

            if (
                configuration.size
                != self.settings.embedding_dimensions
            ):
                raise VectorStoreError(
                    "Vector dimensions are incompatible."
                )

            if (
                configuration.distance
                != models.Distance.COSINE
            ):
                raise VectorStoreError(
                    "Vector distance metric is incompatible."
                )

        except VectorStoreError:
            raise

        except Exception as error:
            raise VectorStoreError(
                "Unable to prepare vector collection."
            ) from error

    @staticmethod
    def _point_id(chunk_id: str) -> str:
        return str(
            uuid5(
                NAMESPACE_URL,
                f"agentic-bi:{chunk_id}",
            )
        )

    def upsert_chunks(
        self,
        chunks,
        embeddings: EmbeddingBatch,
    ) -> int:
        chunks = tuple(chunks)

        if not chunks:
            raise VectorStoreError(
                "No document chunks were provided."
            )

        if len(chunks) != embeddings.count:
            raise VectorStoreError(
                "Chunk and embedding counts differ."
            )

        if (
            embeddings.model_name
            != self.settings.embedding_model
        ):
            raise VectorStoreError(
                "Embedding model is incompatible."
            )

        if (
            embeddings.dimensions
            != self.settings.embedding_dimensions
        ):
            raise VectorStoreError(
                "Embedding dimensions are incompatible."
            )

        identifiers = [
            chunk.chunk_id
            for chunk in chunks
        ]

        if len(set(identifiers)) != len(identifiers):
            raise VectorStoreError(
                "Duplicate chunk identifiers in batch."
            )

        try:
            points = []

            for chunk, vector in zip(
                chunks,
                embeddings.vectors,
                strict=True,
            ):
                payload = {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "filename": chunk.filename,
                    "page_number": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "embedding_model": (
                        embeddings.model_name
                    ),
                }

                points.append(
                    models.PointStruct(
                        id=self._point_id(
                            chunk.chunk_id
                        ),
                        vector=list(vector.values),
                        payload=payload,
                    )
                )

            with self._lock:
                self._ensure_open()

                self._client.upsert(
                    collection_name=self.collection_name,
                    points=points,
                    wait=True,
                )

            return len(points)

        except VectorStoreError:
            raise

        except Exception as error:
            raise VectorStoreError(
                "Unable to store document embeddings."
            ) from error

    def search(
        self,
        vector: EmbeddingVector,
        top_k: int = 3,
        score_threshold: float = 0.25,
    ) -> tuple[RetrievedChunk, ...]:
        if (
            type(top_k) is not int
            or not 1 <= top_k <= 20
        ):
            raise VectorStoreError(
                "Invalid retrieval result limit."
            )

        if not 0.0 <= score_threshold <= 1.0:
            raise VectorStoreError(
                "Invalid similarity threshold."
            )

        try:
            with self._lock:
                self._ensure_open()

                response = self._client.query_points(
                    collection_name=self.collection_name,
                    query=list(vector.values),
                    query_filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="embedding_model",
                                match=models.MatchValue(
                                    value=(
                                        self.settings
                                        .embedding_model
                                    )
                                ),
                            )
                        ]
                    ),
                    limit=top_k,
                    score_threshold=score_threshold,
                    with_payload=True,
                    with_vectors=False,
                )

            matches = []

            for point in response.points:
                payload = point.payload or {}

                score = float(point.score)

                if not -1.00001 <= score <= 1.00001:
                    raise VectorStoreError(
                        "Invalid vector similarity score."
                    )

                score = max(
                    -1.0,
                    min(1.0, score),
                )

                matches.append(
                    RetrievedChunk(
                        chunk_id=payload["chunk_id"],
                        document_id=payload["document_id"],
                        filename=payload["filename"],
                        page_number=payload["page_number"],
                        chunk_index=payload["chunk_index"],
                        text=payload["text"],
                        score=score,
                    )
                )

            return tuple(
                sorted(
                    matches,
                    key=lambda item: (
                        -item.score,
                        item.chunk_id,
                    ),
                )
            )

        except VectorStoreError:
            raise

        except Exception as error:
            raise VectorStoreError(
                "Vector similarity search failed."
            ) from error

    def count(self) -> int:
        try:
            with self._lock:
                self._ensure_open()

                result = self._client.count(
                    collection_name=self.collection_name,
                    exact=True,
                )

                return int(result.count)

        except VectorStoreError:
            raise

        except Exception as error:
            raise VectorStoreError(
                "Unable to count stored vectors."
            ) from error

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._client.close()
                self._closed = True

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> None:
        self.close()
