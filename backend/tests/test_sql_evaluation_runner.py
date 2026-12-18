from unittest.mock import Mock

import pytest

from backend.evaluation.benchmark import (
    load_benchmark,
)

from backend.evaluation.sql_evaluator import (
    SQLCaseResult,
)

from backend.scripts.evaluate_sql import (
    build_report,
    run_cases,
)


@pytest.fixture
def benchmark():

    return load_benchmark()


@pytest.fixture
def successful_result():

    return SQLCaseResult(
        case_id="sql-001",
        status="passed",
        reason="Expected results matched.",
        generated=True,
        executed=True,
        latency_ms=100.0,
        provider="test",
        model="test-model",
        total_tokens=150,
        execution_latency_ms=25.0,
    )


def test_complete_run_report(
    benchmark,
    successful_result,
):

    report = build_report(
        benchmark=benchmark,
        mode="live",
        requested_cases=1,
        results=[successful_result],
        run_status="complete",
        include_examples=False,
    )

    assert report["execution_accuracy"] == 1.0

    assert report["known_total_tokens"] == 150

    assert report["total_cases"] == 1

    assert report["run_status"] == "complete"


def test_empty_interrupted_report(benchmark):

    report = build_report(
        benchmark=benchmark,
        mode="live",
        requested_cases=3,
        results=[],
        run_status="interrupted",
        include_examples=False,
    )

    assert report["total_cases"] == 0

    assert report["requested_cases"] == 3

    assert report["execution_accuracy"] is None

    assert report["known_total_tokens"] is None

    assert report["run_status"] == "interrupted"


def test_partial_report(
    benchmark,
    successful_result,
):

    report = build_report(
        benchmark=benchmark,
        mode="live",
        requested_cases=3,
        results=[successful_result],
        run_status="interrupted",
        include_examples=False,
    )

    assert report["requested_cases"] == 3

    assert report["total_cases"] == 1

    assert report["passed_cases"] == 1

    assert report["run_status"] == "interrupted"


def test_interruption_preserves_completed_results(
    benchmark,
    successful_result,
):

    evaluator = Mock()

    evaluator.evaluate.side_effect = [
        successful_result,
        KeyboardInterrupt(),
    ]

    results = []

    with pytest.raises(KeyboardInterrupt):

        run_cases(
            evaluator,
            benchmark.sql_cases[:3],
            results,
        )

    assert results == [
        successful_result
    ]

    assert evaluator.evaluate.call_count == 2
