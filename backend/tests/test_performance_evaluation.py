"""Tests for evaluation performance analysis."""

import pytest

from backend.evaluation.performance import (
    analyze_report,
    summarize_measurements,
    summarize_tokens,
)


def test_latency_statistics():
    result = summarize_measurements(
        [10.0, 20.0, 30.0]
    )

    assert result["sample_count"] == 3
    assert result["min"] == 10
    assert result["max"] == 30
    assert result["mean"] == 20
    assert result["median"] == 20
    assert result["p95"] is None


def test_p95_nearest_rank():
    result = summarize_measurements(
        list(range(1, 101))
    )

    assert result["p95"] == 95


def test_missing_measurements():
    result = summarize_measurements(
        [None, 10.0, None, 30.0]
    )

    assert result["sample_count"] == 2
    assert result["mean"] == 20


def test_empty_measurements():
    result = summarize_measurements([])

    assert result["sample_count"] == 0
    assert result["mean"] is None
    assert result["p95"] is None


def test_zero_is_valid():
    result = summarize_measurements([0.0])

    assert result["sample_count"] == 1
    assert result["mean"] == 0.0


@pytest.mark.parametrize(
    "value",
    [
        -1,
        float("nan"),
        float("inf"),
        True,
        "100",
    ],
)
def test_invalid_measurements(value):
    with pytest.raises(ValueError):
        summarize_measurements([value])


def test_token_measurement_coverage():
    result = summarize_tokens(
        [
            {"total_tokens": 100},
            {"total_tokens": 200},
            {"total_tokens": None},
        ],
        mode="live",
    )

    assert result["known_total_tokens"] == 300
    assert result["measured_records"] == 2
    assert result["mean_tokens"] == 150
    assert result["measurement_coverage"] == 0.6667


def test_unknown_tokens_not_zero():
    result = summarize_tokens(
        [{"total_tokens": None}],
        mode="live",
    )

    assert result["known_total_tokens"] is None
    assert result["estimated_cost_usd"] is None


def test_unknown_cost_not_fabricated():
    result = summarize_tokens(
        [{"total_tokens": 1500}],
        mode="live",
    )

    assert result["estimated_cost_usd"] is None
    assert result["cost_status"] == "unavailable"


def test_interrupted_sql_report():
    report = {
        "benchmark_version": "1.0.0",
        "mode": "live",
        "run_status": "interrupted",
        "requested_cases": 3,
        "results": [
            {
                "status": "passed",
                "latency_ms": 100.0,
                "total_tokens": 500,
            }
        ],
    }

    result = analyze_report(report, "sql")

    assert result["completed_records"] == 1
    assert result["uncompleted_records"] == 2

    assert (
        result["performance"]["latency_ms"]["mean"]
        == 100.0
    )


def test_agent_modes_remain_separate():
    report = {
        "benchmark_version": "1.0.0",
        "mode": "reference_replay",
        "requested_evaluations": 2,
        "results": [
            {
                "status": "passed",
                "execution_mode": "local",
                "latency_ms": 50.0,
                "workflow_assessment": {
                    "workflow_latency_ms": 40.0
                },
            },
            {
                "status": "passed",
                "execution_mode": "mcp",
                "latency_ms": 80.0,
                "workflow_assessment": {
                    "workflow_latency_ms": 60.0
                },
            },
        ],
    }

    result = analyze_report(report, "agent")

    groups = result["performance_by_mode"]

    assert groups["local"]["latency_ms"]["mean"] == 50
    assert groups["mcp"]["latency_ms"]["mean"] == 80

    assert (
        groups["local"]["workflow_latency_ms"]["mean"]
        == 40
    )

    assert (
        groups["mcp"]["workflow_latency_ms"]["mean"]
        == 60
    )


def test_rag_performance():
    report = {
        "benchmark_version": "1.0.0",
        "mode": "local_retrieval",
        "results": [
            {
                "status": "passed",
                "latency_ms": 10.0,
            },
            {
                "status": "passed",
                "latency_ms": 20.0,
            },
        ],
    }

    result = analyze_report(report, "rag")

    assert (
        result["performance"]["latency_ms"]["mean"]
        == 15.0
    )


def test_invalid_report_mode():
    report = {
        "benchmark_version": "1.0.0",
        "mode": "unknown",
        "results": [],
    }

    with pytest.raises(ValueError):
        analyze_report(report, "sql")


def test_invalid_requested_count():
    report = {
        "benchmark_version": "1.0.0",
        "mode": "live",
        "requested_cases": 0,
        "results": [
            {
                "status": "passed",
                "latency_ms": 20.0,
            }
        ],
    }

    with pytest.raises(ValueError):
        analyze_report(report, "sql")
