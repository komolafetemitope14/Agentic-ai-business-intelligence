import argparse
import json
import os

from pathlib import Path

from backend.app.core.config import PROJECT_ROOT

from backend.evaluation.observability import (
    build_trace_records,
    publish_records,
)


EVALUATION_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "evaluation"
)


def main() -> int:

    parser = argparse.ArgumentParser(
        description=(
            "Export privacy-limited benchmark "
            "metadata to LangSmith."
        )
    )

    parser.add_argument(
        "--kind",
        choices=["sql", "rag", "agent"],
        required=True,
    )

    parser.add_argument(
        "--report",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
    )

    parser.add_argument(
        "--send-to-langsmith",
        action="store_true",
        help="Explicitly authorize external metadata export.",
    )

    args = parser.parse_args()

    report_path = args.report.resolve()

    evaluation_directory = (
        EVALUATION_DIRECTORY.resolve()
    )

    if not report_path.is_relative_to(
        evaluation_directory
    ):

        parser.error(
            "Report must be inside the local evaluation directory."
        )

    if (
        not report_path.is_file()
        or report_path.suffix != ".json"
        or not report_path.name.startswith(
            f"{args.kind}-"
        )
    ):

        parser.error(
            "Invalid evaluation report file."
        )

    try:

        report = json.loads(
            report_path.read_text(
                encoding="utf-8"
            )
        )

        records = build_trace_records(
            report,
            args.kind,
        )

    except Exception as error:

        print(
            "Invalid evaluation report:",
            type(error).__name__,
        )

        return 1

    if not records:

        print(
            "No completed evaluation records to export."
        )

        return 1

    if args.limit is not None:

        if not 1 <= args.limit <= len(records):

            parser.error(
                "Invalid export record limit."
            )

        records = records[:args.limit]

    print("=== LANGSMITH METADATA EXPORT ===")

    print("Evaluation kind:", args.kind)

    print("Records:", len(records))

    print(
        "External export authorized:",
        args.send_to_langsmith,
    )

    print("\n=== PAYLOAD PREVIEW ===")

    print(
        json.dumps(
            [
                {
                    "inputs": record.trace_inputs(),
                    "outputs": record.trace_outputs(),
                }
                for record in records
            ],
            indent=2,
            allow_nan=False,
        )
    )

    if not args.send_to_langsmith:

        print(
            "\nDry run complete. "
            "No external metadata was transmitted."
        )

        return 0

    api_key = os.environ.get(
        "LANGSMITH_API_KEY",
        "",
    ).strip()

    if not api_key:

        print(
            "LANGSMITH_API_KEY is not configured."
        )

        return 1

    project = os.environ.get(
        "LANGSMITH_PROJECT",
        "agentic-bi-evaluation",
    ).strip()

    if not project:

        print(
            "A LangSmith project name is required."
        )

        return 1

    try:

        from langsmith import Client

        client = Client(
            api_key=api_key,
            api_url="https://api.smith.langchain.com",
            auto_batch_tracing=False,
        )

        run_ids = publish_records(
            records=records,
            client=client,
            project_name=project,
            consent=True,
        )

    except Exception as error:

        print(
            "LangSmith export failed:",
            type(error).__name__,
        )

        return 1

    print("\n=== EXPORT COMPLETE ===")

    print("Project:", project)

    print("Submitted runs:", len(run_ids))

    for run_id in run_ids:

        print("Run ID:", run_id)

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
