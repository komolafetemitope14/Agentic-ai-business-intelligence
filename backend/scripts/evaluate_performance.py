"""Analyze saved evaluation reports locally."""

import argparse
import json

from datetime import datetime, timezone
from pathlib import Path

from backend.evaluation.performance import (
    analyze_report,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

EVALUATION_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "evaluation"
)


def identify_kind(path: Path) -> str:
    """Identify an existing evaluation report."""

    for kind in ("sql", "rag", "agent"):
        if path.name.startswith(f"{kind}-"):
            return kind

    raise ValueError(
        "Unsupported evaluation report filename."
    )


def load_report(path: Path) -> dict:
    """Read only local evaluation JSON reports."""

    path = path.resolve()

    if not path.is_relative_to(
        EVALUATION_DIRECTORY.resolve()
    ):
        raise ValueError(
            "Report must be in the evaluation directory."
        )

    if path.suffix != ".json":
        raise ValueError(
            "Expected a JSON evaluation report."
        )

    report = json.loads(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(report, dict):
        raise ValueError(
            "Invalid evaluation report."
        )

    return report


def print_summary(summary: dict) -> None:
    """Display measurements without raw business data."""

    print("\n" + "=" * 65)

    print("Report:", summary["source_report"])
    print("Kind:", summary["kind"])
    print("Mode:", summary["mode"])
    print("Completed:", summary["completed_records"])
    print("Requested:", summary["requested_records"])
    print("Uncompleted:", summary["uncompleted_records"])

    if summary["kind"] == "agent":
        groups = summary["performance_by_mode"]
    else:
        groups = {
            summary["mode"]: summary["performance"]
        }

    for name, metrics in groups.items():

        print("\nExecution group:", name)

        print(
            json.dumps(
                metrics,
                indent=2,
                allow_nan=False,
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze existing AI evaluation reports."
        )
    )

    parser.add_argument(
        "reports",
        nargs="+",
        type=Path,
        help="Paths to saved evaluation JSON reports.",
    )

    args = parser.parse_args()

    summaries = []
    seen_paths = set()

    for path in args.reports:

        path = path.resolve()

        if path in seen_paths:
            continue

        seen_paths.add(path)

        kind = identify_kind(path)
        report = load_report(path)

        summary = analyze_report(
            report,
            kind,
        )

        summary["source_report"] = path.name

        summaries.append(summary)

        print_summary(summary)

    timestamp = datetime.now(timezone.utc)

    output = {
        "created_at": timestamp.isoformat(),
        "report_type": "performance_evaluation",
        "source_report_count": len(summaries),
        "notes": [
            "Live and reference replay results are separate.",
            "Agent local and MCP results are separate.",
            "P95 uses nearest rank with at least 20 samples.",
            "Missing measurements are not treated as zero.",
            "Exact provider costs are not calculated.",
        ],
        "reports": summaries,
    }

    EVALUATION_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        EVALUATION_DIRECTORY
        / (
            "performance-"
            + timestamp.strftime(
                "%Y%m%dT%H%M%S%fZ"
            )
            + ".json"
        )
    )

    output_path.write_text(
        json.dumps(
            output,
            indent=2,
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print("\n" + "=" * 65)

    print("Source reports:", len(summaries))
    print("Performance report:", output_path)

    print("External AI requests: 0")

    print(
        "PERFORMANCE EVALUATION COMPLETED"
    )


if __name__ == "__main__":
    main()
