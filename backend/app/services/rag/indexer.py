from pathlib import Path
from time import perf_counter

from backend.app.schemas.knowledge import (
    KnowledgeIndexResult,
)

from backend.app.services.rag.document_loader import (
    DocumentLoader,
)

from backend.app.services.rag.chunker import (
    DocumentChunker,
)

from backend.app.services.rag.embedding import (
    EmbeddingService,
)

from backend.app.services.rag.vector_store import (
    VectorStoreService,
)


class KnowledgeIndexError(Exception):
    """Represent business knowledge indexing failures."""


class KnowledgeIndexer:
    """Index business documents into vector storage."""

    MAX_DOCUMENTS = 100

    MAX_TOTAL_CHUNKS = 10000

    INDEX_BATCH_SIZE = 64

    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: VectorStoreService,
        loader: DocumentLoader | None = None,
        chunker: DocumentChunker | None = None,
    ) -> None:

        self.embedding_service = embedding_service

        self.vector_store = vector_store

        self.loader = loader or DocumentLoader()

        self.chunker = chunker or DocumentChunker(
            model_name=(
                embedding_service.settings.embedding_model
            ),
            local_files_only=(
                embedding_service.settings
                .embedding_local_files_only
            ),
        )

    def index_directory(
        self,
        directory: str | Path,
    ) -> KnowledgeIndexResult:

        started = perf_counter()

        directory = Path(directory)

        if not directory.is_dir():
            raise KnowledgeIndexError(
                "Knowledge directory does not exist."
            )

        try:
            paths = sorted(
                path
                for path in directory.iterdir()
                if (
                    path.is_file()
                    and not path.is_symlink()
                    and path.suffix.lower()
                    in DocumentLoader.SUPPORTED_EXTENSIONS
                )
            )

            if not paths:
                raise KnowledgeIndexError(
                    "No supported documents were found."
                )

            if len(paths) > self.MAX_DOCUMENTS:
                raise KnowledgeIndexError(
                    "Document count exceeds the limit."
                )

            documents = set()

            chunks = []

            for path in paths:

                document = self.loader.load(path)

                if document.document_id in documents:
                    continue

                documents.add(document.document_id)

                chunks.extend(
                    self.chunker.chunk_document(document)
                )

                if len(chunks) > self.MAX_TOTAL_CHUNKS:
                    raise KnowledgeIndexError(
                        "Knowledge chunk count exceeds "
                        "the limit."
                    )

            processed_points = 0

            for start in range(
                0,
                len(chunks),
                self.INDEX_BATCH_SIZE,
            ):

                batch_chunks = chunks[
                    start:start + self.INDEX_BATCH_SIZE
                ]

                embeddings = (
                    self.embedding_service.embed_texts(
                        [
                            chunk.text
                            for chunk in batch_chunks
                        ]
                    )
                )

                processed_points += (
                    self.vector_store.upsert_chunks(
                        batch_chunks,
                        embeddings,
                    )
                )

            return KnowledgeIndexResult(
                document_count=len(documents),
                chunk_count=len(chunks),
                processed_points=processed_points,
                stored_vectors=self.vector_store.count(),
                embedding_model=(
                    self.embedding_service.settings
                    .embedding_model
                ),
                device=(
                    self.embedding_service.device
                    .selected_device
                ),
                latency_ms=round(
                    (perf_counter() - started) * 1000,
                    3,
                ),
            )

        except KnowledgeIndexError:
            raise

        except Exception as error:
            raise KnowledgeIndexError(
                "Unable to index business knowledge."
            ) from error
