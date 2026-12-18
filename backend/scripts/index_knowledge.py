import argparse

from pathlib import Path

from backend.app.core.config import (
    PROJECT_ROOT,
    get_settings,
)

from backend.app.services.rag.embedding import (
    EmbeddingService,
)

from backend.app.services.rag.indexer import (
    KnowledgeIndexer,
)

from backend.app.services.rag.vector_store import (
    VectorStoreService,
)


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Index local business knowledge."
    )

    parser.add_argument(
        "--directory",
        type=Path,
        default=(
            PROJECT_ROOT
            / "data"
            / "samples"
            / "knowledge"
        ),
    )

    args = parser.parse_args()

    settings = get_settings()

    embedding = EmbeddingService(
        settings=settings,
    )

    with VectorStoreService(
        settings=settings,
    ) as store:

        indexer = KnowledgeIndexer(
            embedding_service=embedding,
            vector_store=store,
        )

        result = indexer.index_directory(
            args.directory
        )

        print("\n=== KNOWLEDGE INDEXING SUMMARY ===")

        print(result.model_dump_json(indent=2))

        print("\nKNOWLEDGE INDEXING PASSED")


if __name__ == "__main__":
    main()
