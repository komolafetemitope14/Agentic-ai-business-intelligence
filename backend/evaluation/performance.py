"""Performance analysis of recorded evaluation results."""

import math

from statistics import mean, median
from typing import Any


MIN_P95_SAMPLES = 20


def validate_number(value: Any) -> float:
    """Validate a non-negative, finite measurement."""

    if isinstance(value, bool):
        raise ValueError(
            "Boolean values are not valid measurements."
        )

    if not isinstance(value, (int, float)):
        raise ValueError(
            "Measurement must be numeric."
        )

    number = float(value)

    if not math.isfinite(number) or number < 0:
        raise ValueError(
            "Measurement must be finite and non-negative."
        )

    return number


def summarize_measurements(
    values: list[float | None],
) -> dict:
    """Calculate descriptive performance statistics."""

    measurements = sorted(
        validate_number(value)
        for value in values
        if value is not None
    )

    count = len(measurements)

    if not count:
        return {
            "sample_count": 0,
            "min": None,
            "max": None,
            "mean": None,
            "median": None,
            "p95": None,
        }

    p95 = None

    if count >= MIN_P95_SAMPLES:
        rank = math.ceil(count * 0.95)
        p95 = round(measurements[rank - 1], 3)

    return {
        "sample_count": count,
        "min": round(measurements[0], 3),
        "max": round(measurements[-1], 3),
        "mean": round(mean(measurements), 3),
        "median": round(median(measurements), 3),
        "p95": p95,
    }


def summarize_tokens(
    records: list[dict],
    mode: str,
) -> dict:
    """Summarize known token usage without estimating costs."""

    tokens = []

    for record in records:
        value = record.get("total_tokens")

        if value is None:
            continue

        if type(value) is not int or value < 0:
            raise ValueError(
                "Token count must be a non-negative integer."
            )

        tokens.append(value)

    record_count = len(records)
    measured_count = len(tokens)

    return {
        "records": record_count,
        "measured_records": measured_count,
        "measurement_coverage": (
            round(measured_count / record_count, 4)
            if record_count
            else None
        ),
        "known_total_tokens": (
            sum(tokens) if tokens else None
        ),
        "mean_tokens": (
            round(mean(tokens), 3)
            if tokens
            else None
        ),
        "estimated_cost_usd": None,
        "cost_status": (
            "unavailable"
            if mode == "live"
            else "not_applicable_to_local_replay"
        ),
    }


def workflow_latency(record: dict) -> float | None:
    """Extract recorded agent workflow latency."""

    assessment = record.get("workflow_assessment")

    if assessment is None:
        return None

    if not isinstance(assessment, dict):
        raise ValueError(
            "Invalid workflow assessment."
        )

    return assessment.get("workflow_latency_ms")


def summarize_records(
    records: list[dict],
    kind: str,
    mode: str,
) -> dict:
    """Summarize one comparable evaluation group."""

    result = {
        "completed_records": len(records),
        "passed_records": sum(
            record.get("status") == "passed"
            for record in records
        ),
        "latency_ms": summarize_measurements(
            [
                record.get("latency_ms")
                for record in records
            ]
        ),
    }

    if kind == "sql":
        result["generation_latency_ms"] = (
            summarize_measurements(
                [
                    record.get("generation_latency_ms")
                    for record in records
                ]
            )
        )

        result["execution_latency_ms"] = (
            summarize_measurements(
                [
                    record.get("execution_latency_ms")
                    for record in records
                ]
            )
        )

        result["tokens"] = summarize_tokens(
            records,
            mode,
        )

    elif kind == "agent":
        result["planning_latency_ms"] = (
            summarize_measurements(
                [
                    record.get("planning_latency_ms")
                    for record in records
                ]
            )
        )

        result["workflow_latency_ms"] = (
            summarize_measurements(
                [
                    workflow_latency(record)
                    for record in records
                ]
            )
        )

        result["tokens"] = summarize_tokens(
            records,
            mode,
        )

    elif kind == "rag":
        result["measurement_type"] = (
            "local_knowledge_retrieval"
        )

    else:
        raise ValueError(
            "Unsupported evaluation kind."
        )

    return result


def analyze_report(
    report: dict,
    kind: str,
) -> dict:
    """Analyze a report without mixing execution modes."""

    allowed_modes = {
        "sql": {"reference_replay", "live"},
        "rag": {"local_retrieval"},
        "agent": {"reference_replay", "live"},
    }

    if kind not in allowed_modes:
        raise ValueError(
            "Unsupported evaluation kind."
        )

    mode = report.get("mode")

    if mode not in allowed_modes[kind]:
        raise ValueError(
            "Unsupported evaluation mode."
        )

    records = report.get("results")

    if not isinstance(records, list):
        raise ValueError(
            "Report results must be a list."
        )

    if any(
        not isinstance(record, dict)
        for record in records
    ):
        raise ValueError(
            "Invalid evaluation record."
        )

    requested = report.get(
        "requested_cases"
        if kind == "sql"
        else "requested_evaluations"
    )

    if requested is not None:
        if (
            type(requested) is not int
            or requested < len(records)
        ):
            raise ValueError(
                "Invalid requested evaluation count."
            )

    result = {
        "benchmark_version": report[
            "benchmark_version"
        ],
        "dataset_sha256": report.get(
            "dataset_sha256"
        ),
        "kind": kind,
        "mode": mode,
        "run_status": report.get(
            "run_status",
            "not_recorded",
        ),
        "requested_records": requested,
        "completed_records": len(records),
        "uncompleted_records": (
            requested - len(records)
            if requested is not None
            else None
        ),
    }

    if kind == "agent":
        groups = {}

        for record in records:
            execution_mode = record.get(
                "execution_mode"
            )

            if execution_mode not in {
                "local",
                "mcp",
            }:
                raise ValueError(
                    "Invalid agent execution mode."
                )

            groups.setdefault(
                execution_mode,
                [],
            ).append(record)

        result["performance_by_mode"] = {
            execution_mode: summarize_records(
                group,
                kind,
                mode,
            )
            for execution_mode, group
            in sorted(groups.items())
        }

    else:
        result["performance"] = summarize_records(
            records,
            kind,
            mode,
        )

    return result
