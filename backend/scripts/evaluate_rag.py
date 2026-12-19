import argparse
import hashlib
import json

from dataclasses import asdict

from datetime import datetime, timezone

from time import perf_counter

from backend.app.core.config import (
    PROJECT_ROOT,
    Settings,
)

from backend.app.services.rag.embedding import (
    EmbeddingService,
)

from backend.app.services.rag.indexer import (
    KnowledgeIndexer,
)

from backend.app.services.rag.retrieval import (
    RetrievalService,
)

from backend.app.services.rag.vector_store import (
    VectorStoreService,
)

from backend.evaluation.benchmark import (
    load_benchmark,
)

from backend.evaluation.rag_evaluator import (
    RAGEvaluator,
    summarize_retrieval,
)


def main() -> int:

    parser = argparse.ArgumentParser(
        description="Evaluate local business knowledge retrieval."
    )

    parser.add_argument(
        "--device",
        choices=["cpu", "cuda", "auto"],
        default="cpu",
        help="Embedding processing device.",
    )

    args = parser.parse_args()

    benchmark = load_benchmark()

    settings = Settings(
        _env_file=None,
        embedding_device=args.device,
        embedding_local_files_only=True,
    )

    print("=== RAG RETRIEVAL EVALUATION ===")

    print("Benchmark:", benchmark.version)

    print("Embedding model:", settings.embedding_model)

    print("Requested device:", args.device)

    print(
        "Local model files only:",
        settings.embedding_local_files_only,
    )

    print(
        "Evaluation cases:",
        len(benchmark.retrieval_cases),
        flush=True,
    )

    documents = []

    for path in sorted(
        benchmark.knowledge_path.iterdir()
    ):

        if (
            path.is_file()
            and path.suffix.lower()
            in {".md", ".txt", ".pdf"}
        ):

            documents.append({
                "filename": path.name,
                "sha256": hashlib.sha256(
                    path.read_bytes()
                ).hexdigest(),
            })

    started = perf_counter()

    print(
        "\n=== Preparing in-memory knowledge index ===",
        flush=True,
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

        indexing = indexer.index_directory(
            benchmark.knowledge_path
        )

        preparation_latency_ms = round(
            (perf_counter() - started) * 1000,
            3,
        )

        print(
            "Indexed documents:",
            indexing.document_count,
        )

        print(
            "Indexed chunks:",
            indexing.chunk_count,
        )

        print(
            "Stored vectors:",
            indexing.stored_vectors,
        )

        retrieval = RetrievalService(
            embedding_service=embedding,
            vector_store=store,
            settings=settings,
        )

        evaluator = RAGEvaluator(
            retrieval_service=retrieval
        )

        results = []

        for index, case in enumerate(
            benchmark.retrieval_cases,
            start=1,
        ):

            print(
                f"\n[{index}/"
                f"{len(benchmark.retrieval_cases)}]"
                f" {case.case_id}"
            )

            print("Question:", case.question)

            result = evaluator.evaluate(
                case
            )

            results.append(result)

            print("Status:", result.status)

            print(
                "Expected:",
                result.expected_filenames,
            )

            print(
                "Retrieved:",
                result.retrieved_filenames,
            )

            print(
                "Latency:",
                f"{result.latency_ms:.3f} ms",
                flush=True,
            )

    summary = summarize_retrieval(
        results
    )

    report = {
        "benchmark_version": benchmark.version,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "mode": "local_retrieval",

        "embedding_model": settings.embedding_model,

        "embedding_dimensions": (
            settings.embedding_dimensions
        ),

        "requested_device": args.device,

        "documents": documents,

        "indexing": {
            "document_count": (
                indexing.document_count
            ),
            "chunk_count": indexing.chunk_count,
            "stored_vectors": indexing.stored_vectors,
            "preparation_latency_ms": (
                preparation_latency_ms
            ),
        },

        "summary": summary,

        "results": [
            asdict(result)
            for result in results
        ],
    }

    output_directory = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "evaluation"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S%fZ")

    report_path = (
        output_directory
        / f"rag-{timestamp}.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("\n=== RAG EVALUATION SUMMARY ===")

    for name, value in summary.items():

        if isinstance(value, float):

            if name.endswith("_ms"):

                formatted = f"{value:.3f} ms"

            else:

                formatted = f"{value:.4f}"

        else:

            formatted = str(value)

        print(f"{name}: {formatted}")

    print("\nReport:", report_path)

    return (
        0
        if summary["passed_cases"] == len(results)
        else 1
    )


if __name__ == "__main__":

    raise SystemExit(main())
