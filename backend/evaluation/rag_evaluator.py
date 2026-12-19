from collections.abc import Sequence

from dataclasses import dataclass

from statistics import mean

from time import perf_counter

from typing import Literal

from backend.evaluation.benchmark import (
    RetrievalBenchmarkCase,
)

from backend.app.services.rag.retrieval import (
    RetrievalService,
)


RetrievalEvaluationStatus = Literal[
    "passed",
    "failed",
    "error",
]


@dataclass(frozen=True)
class RetrievalCaseResult:
    """Record document retrieval quality."""

    case_id: str

    status: RetrievalEvaluationStatus

    reason: str

    expected_filenames: tuple[str, ...]

    retrieved_filenames: tuple[str, ...]

    top_k: int

    score_threshold: float

    expect_abstention: bool

    latency_ms: float

    hit_at_one: float | None = None

    hit_at_three: float | None = None

    hit_at_k: float | None = None

    recall_at_k: float | None = None

    reciprocal_rank: float | None = None

    abstention_correct: bool | None = None


def score_retrieval(
    case: RetrievalBenchmarkCase,
    filenames: Sequence[str],
    latency_ms: float,
) -> RetrievalCaseResult:
    """Measure document relevance at returned chunk ranks."""

    retrieved = tuple(
        filenames[:case.top_k]
    )

    expected = set(
        case.expected_filenames
    )

    common = {
        "case_id": case.case_id,
        "expected_filenames": tuple(
            case.expected_filenames
        ),
        "retrieved_filenames": retrieved,
        "top_k": case.top_k,
        "score_threshold": case.score_threshold,
        "expect_abstention": (
            case.expect_abstention
        ),
        "latency_ms": latency_ms,
    }

    if case.expect_abstention:

        correct = not retrieved

        return RetrievalCaseResult(
            status=(
                "passed"
                if correct
                else "failed"
            ),
            reason=(
                "Correctly abstained."
                if correct
                else "Unexpected knowledge was retrieved."
            ),
            abstention_correct=correct,
            **common,
        )

    matched_documents = (
        expected.intersection(retrieved)
    )

    first_rank = next(
        (
            index
            for index, filename in enumerate(
                retrieved,
                start=1,
            )
            if filename in expected
        ),
        None,
    )

    hit_at_one = float(
        first_rank == 1
    )

    hit_at_three = (
        float(
            any(
                filename in expected
                for filename in retrieved[:3]
            )
        )
        if case.top_k >= 3
        else None
    )

    hit_at_k = float(
        bool(matched_documents)
    )

    recall_at_k = (
        len(matched_documents)
        / len(expected)
    )

    reciprocal_rank = (
        1.0 / first_rank
        if first_rank is not None
        else 0.0
    )

    correct = recall_at_k == 1.0

    return RetrievalCaseResult(
        status=(
            "passed"
            if correct
            else "failed"
        ),
        reason=(
            "All expected documents were retrieved."
            if correct
            else "Expected documents are missing."
        ),
        hit_at_one=hit_at_one,
        hit_at_three=hit_at_three,
        hit_at_k=hit_at_k,
        recall_at_k=recall_at_k,
        reciprocal_rank=reciprocal_rank,
        **common,
    )


class RAGEvaluator:
    """Evaluate the existing local retrieval service."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
    ):

        self._retrieval = retrieval_service

    def evaluate(
        self,
        case: RetrievalBenchmarkCase,
    ) -> RetrievalCaseResult:

        started = perf_counter()

        try:

            result = self._retrieval.retrieve(
                question=case.question,
                top_k=case.top_k,
                score_threshold=(
                    case.score_threshold
                ),
            )

            filenames = [
                match.filename
                for match in result.matches
            ]

            return score_retrieval(
                case=case,
                filenames=filenames,
                latency_ms=result.latency_ms,
            )

        except Exception as error:

            elapsed = round(
                (perf_counter() - started) * 1000,
                3,
            )

            abstention = case.expect_abstention

            return RetrievalCaseResult(
                case_id=case.case_id,
                status="error",
                reason=(
                    "Retrieval failed: "
                    f"{type(error).__name__}"
                ),
                expected_filenames=tuple(
                    case.expected_filenames
                ),
                retrieved_filenames=(),
                top_k=case.top_k,
                score_threshold=case.score_threshold,
                expect_abstention=abstention,
                latency_ms=elapsed,
                hit_at_one=(
                    None if abstention else 0.0
                ),
                hit_at_three=(
                    0.0
                    if not abstention and case.top_k >= 3
                    else None
                ),
                hit_at_k=(
                    None if abstention else 0.0
                ),
                recall_at_k=(
                    None if abstention else 0.0
                ),
                reciprocal_rank=(
                    None if abstention else 0.0
                ),
                abstention_correct=(
                    False if abstention else None
                ),
            )

    def evaluate_all(
        self,
        cases: Sequence[RetrievalBenchmarkCase],
    ) -> list[RetrievalCaseResult]:

        return [
            self.evaluate(case)
            for case in cases
        ]


def average_metric(
    results,
    name: str,
) -> float | None:

    measurements = [
        getattr(result, name)
        for result in results
        if getattr(result, name) is not None
    ]

    return (
        mean(measurements)
        if measurements
        else None
    )


def summarize_retrieval(
    results: Sequence[RetrievalCaseResult],
) -> dict:
    """Aggregate relevance and abstention separately."""

    retrieval_results = [
        result
        for result in results
        if not result.expect_abstention
    ]

    abstention_results = [
        result
        for result in results
        if result.expect_abstention
    ]

    passed = sum(
        result.status == "passed"
        for result in results
    )

    errors = sum(
        result.status == "error"
        for result in results
    )

    return {
        "total_cases": len(results),

        "passed_cases": passed,

        "error_cases": errors,

        "retrieval_cases": len(
            retrieval_results
        ),

        "abstention_cases": len(
            abstention_results
        ),

        "pass_rate": (
            passed / len(results)
            if results
            else None
        ),

        "top_k_values": sorted({
            result.top_k
            for result in retrieval_results
        }),

        "hit_at_1": average_metric(
            retrieval_results,
            "hit_at_one",
        ),

        "hit_at_3": average_metric(
            retrieval_results,
            "hit_at_three",
        ),

        "hit_at_k": average_metric(
            retrieval_results,
            "hit_at_k",
        ),

        "recall_at_k": average_metric(
            retrieval_results,
            "recall_at_k",
        ),

        "mrr_at_k": average_metric(
            retrieval_results,
            "reciprocal_rank",
        ),

        "abstention_accuracy": average_metric(
            abstention_results,
            "abstention_correct",
        ),

        "mean_retrieval_latency_ms": average_metric(
            retrieval_results,
            "latency_ms",
        ),

        "mean_overall_latency_ms": average_metric(
            results,
            "latency_ms",
        ),
    }
