from types import SimpleNamespace

from unittest.mock import Mock

import pytest

from backend.evaluation.benchmark import (
    RetrievalBenchmarkCase,
)

from backend.evaluation.rag_evaluator import (
    RAGEvaluator,
    score_retrieval,
    summarize_retrieval,
)


@pytest.fixture
def retrieval_case():

    return RetrievalBenchmarkCase(
        case_id="rag-001",
        question="How is revenue calculated?",
        expected_filenames=[
            "business_metrics.md"
        ],
    )


@pytest.fixture
def abstention_case():

    return RetrievalBenchmarkCase(
        case_id="rag-002",
        question="An unrelated question.",
        expected_filenames=[],
        expect_abstention=True,
        score_threshold=0.99,
    )


def test_first_rank_relevance(retrieval_case):

    result = score_retrieval(
        retrieval_case,
        ["business_metrics.md"],
        10.0,
    )

    assert result.status == "passed"

    assert result.hit_at_one == 1.0

    assert result.hit_at_three == 1.0

    assert result.reciprocal_rank == 1.0


def test_second_rank_relevance(retrieval_case):

    result = score_retrieval(
        retrieval_case,
        [
            "performance_policy.md",
            "business_metrics.md",
        ],
        10.0,
    )

    assert result.hit_at_one == 0.0

    assert result.hit_at_three == 1.0

    assert result.reciprocal_rank == 0.5


def test_missing_relevant_document(retrieval_case):

    result = score_retrieval(
        retrieval_case,
        ["performance_policy.md"],
        10.0,
    )

    assert result.status == "failed"

    assert result.hit_at_k == 0.0

    assert result.recall_at_k == 0.0

    assert result.reciprocal_rank == 0.0


def test_duplicate_chunks_preserve_rank(retrieval_case):

    result = score_retrieval(
        retrieval_case,
        [
            "performance_policy.md",
            "performance_policy.md",
            "business_metrics.md",
        ],
        10.0,
    )

    assert result.hit_at_one == 0.0

    assert result.hit_at_three == 1.0

    assert result.reciprocal_rank == pytest.approx(
        1 / 3
    )


def test_document_recall_deduplicates_chunks():

    case = RetrievalBenchmarkCase(
        case_id="rag-003",
        question="Compare policies and metrics.",
        expected_filenames=[
            "performance_policy.md",
            "business_metrics.md",
        ],
    )

    result = score_retrieval(
        case,
        [
            "business_metrics.md",
            "business_metrics.md",
            "business_metrics.md",
        ],
        10.0,
    )

    assert result.recall_at_k == 0.5

    assert result.status == "failed"


def test_correct_abstention(abstention_case):

    result = score_retrieval(
        abstention_case,
        [],
        10.0,
    )

    assert result.status == "passed"

    assert result.abstention_correct is True

    assert result.hit_at_one is None


def test_incorrect_abstention(abstention_case):

    result = score_retrieval(
        abstention_case,
        ["business_metrics.md"],
        10.0,
    )

    assert result.status == "failed"

    assert result.abstention_correct is False


def test_retrieval_service_integration(retrieval_case):

    service = Mock()

    service.retrieve.return_value = SimpleNamespace(
        matches=[
            SimpleNamespace(
                filename="business_metrics.md"
            )
        ],
        latency_ms=8.0,
    )

    result = RAGEvaluator(
        service
    ).evaluate(
        retrieval_case
    )

    assert result.status == "passed"

    assert result.latency_ms == 8.0

    service.retrieve.assert_called_once_with(
        question=retrieval_case.question,
        top_k=3,
        score_threshold=0.25,
    )


def test_retrieval_error_is_sanitized(retrieval_case):

    service = Mock()

    service.retrieve.side_effect = RuntimeError(
        "private-storage-information"
    )

    result = RAGEvaluator(
        service
    ).evaluate(
        retrieval_case
    )

    assert result.status == "error"

    assert result.hit_at_k == 0.0

    assert (
        "private-storage-information"
        not in result.reason
    )


def test_abstention_error_is_not_success(
    abstention_case,
):

    service = Mock()

    service.retrieve.side_effect = RuntimeError(
        "Storage unavailable"
    )

    result = RAGEvaluator(
        service
    ).evaluate(
        abstention_case
    )

    assert result.status == "error"

    assert result.abstention_correct is False


def test_retrieval_and_abstention_aggregated_separately(
    retrieval_case,
    abstention_case,
):

    relevant = score_retrieval(
        retrieval_case,
        ["business_metrics.md"],
        8.0,
    )

    abstained = score_retrieval(
        abstention_case,
        [],
        12.0,
    )

    summary = summarize_retrieval(
        [relevant, abstained]
    )

    assert summary["total_cases"] == 2

    assert summary["hit_at_1"] == 1.0

    assert summary["abstention_accuracy"] == 1.0

    assert summary[
        "mean_retrieval_latency_ms"
    ] == 8.0

    assert summary[
        "mean_overall_latency_ms"
    ] == 10.0


def test_empty_summary():

    summary = summarize_retrieval([])

    assert summary["total_cases"] == 0

    assert summary["hit_at_1"] is None

    assert summary["abstention_accuracy"] is None
