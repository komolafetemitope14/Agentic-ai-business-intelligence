from collections.abc import Callable, Sequence

from dataclasses import dataclass

from math import isclose, isfinite

from time import perf_counter

from typing import Literal

import pandas as pd

from backend.evaluation.benchmark import (
    SQLBenchmarkCase,
)

from backend.app.services.sql_execution import (
    SQLExecutionService,
)


EvaluationStatus = Literal[
    "passed",
    "incorrect",
    "generation_incomplete",
    "generation_error",
    "execution_error",
]


REFERENCE_SQL = {
    "sql-001": """
        SELECT SUM(revenue) AS total_revenue
        FROM sales
    """,

    "sql-002": """
        SELECT SUM(profit) AS total_profit
        FROM sales
    """,

    "sql-003": """
        SELECT COUNT(DISTINCT order_id) AS total_orders
        FROM sales
    """,

    "sql-004": """
        SELECT SUM(quantity) AS total_units_sold
        FROM sales
    """,

    "sql-005": """
        SELECT
            SUM(revenue)
            / NULLIF(COUNT(DISTINCT order_id), 0)
            AS average_order_value
        FROM sales
    """,

    "sql-006": """
        SELECT
            ROUND(
                100.0 * SUM(profit)
                / NULLIF(SUM(revenue), 0),
                2
            ) AS profit_margin
        FROM sales
    """,

    "sql-007": """
        SELECT
            region,
            SUM(revenue) AS total_revenue
        FROM sales
        GROUP BY region
        ORDER BY total_revenue DESC, region ASC
    """,

    "sql-008": """
        SELECT
            product,
            SUM(revenue) AS total_revenue
        FROM sales
        GROUP BY product
        ORDER BY total_revenue DESC, product ASC
    """,
}


@dataclass(frozen=True)
class SQLCandidate:
    """Represent generated SQL and planning telemetry."""

    sql: str | None

    status: str = "success"

    provider: str = "reference"

    model: str = "fixed-sql"

    total_tokens: int | None = None

    generation_latency_ms: float | None = None


@dataclass(frozen=True)
class SQLCaseResult:
    """Record a single SQL evaluation outcome."""

    case_id: str

    status: EvaluationStatus

    reason: str

    generated: bool

    executed: bool

    latency_ms: float

    provider: str | None = None

    model: str | None = None

    total_tokens: int | None = None

    generation_latency_ms: float | None = None

    execution_latency_ms: float | None = None


def scalar_matches(
    expected: object,
    actual: object,
    absolute_tolerance: float = 0.000001,
) -> bool:
    """Compare values without treating booleans as numbers."""

    if expected is None or actual is None:

        return expected is actual

    if isinstance(expected, bool) or isinstance(actual, bool):

        return (
            type(expected) is type(actual)
            and expected == actual
        )

    if isinstance(expected, int) and isinstance(actual, int):

        return expected == actual

    if (
        isinstance(expected, (int, float))
        and isinstance(actual, (int, float))
    ):

        try:

            if not (
                isfinite(expected)
                and isfinite(actual)
            ):
                return False

            return isclose(
                expected,
                actual,
                rel_tol=0.0,
                abs_tol=absolute_tolerance,
            )

        except (OverflowError, ValueError):

            return False

    return (
        type(expected) is type(actual)
        and expected == actual
    )


def row_matches(
    expected: Sequence[object],
    actual: Sequence[object],
) -> bool:

    if len(expected) != len(actual):

        return False

    return all(
        scalar_matches(left, right)
        for left, right in zip(expected, actual)
    )


def unordered_rows_match(
    expected_rows: Sequence[Sequence[object]],
    actual_rows: Sequence[Sequence[object]],
) -> bool:
    """Match rows while preserving duplicate multiplicities."""

    if len(expected_rows) != len(actual_rows):

        return False

    assignments = [-1] * len(actual_rows)

    def assign(
        expected_index: int,
        visited: set[int],
    ) -> bool:

        expected = expected_rows[expected_index]

        for actual_index, actual in enumerate(actual_rows):

            if actual_index in visited:

                continue

            if not row_matches(expected, actual):

                continue

            visited.add(actual_index)

            previous = assignments[actual_index]

            if previous == -1 or assign(
                previous,
                visited,
            ):

                assignments[actual_index] = (
                    expected_index
                )

                return True

        return False

    return all(
        assign(index, set())
        for index in range(len(expected_rows))
    )


def compare_sql_result(
    case: SQLBenchmarkCase,
    columns: Sequence[str],
    rows: Sequence[Sequence[object]],
    truncated: bool = False,
) -> tuple[bool, str]:
    """Compare an execution result against expected data."""

    if truncated:

        return False, "Execution result was truncated."

    expected_columns = [
        column.casefold()
        for column in case.expected_columns
    ]

    actual_columns = [
        column.casefold()
        for column in columns
    ]

    if expected_columns != actual_columns:

        return False, "Output columns do not match."

    if len(rows) != len(case.expected_rows):

        return False, "Returned row count does not match."

    if case.ordered:

        matched = all(
            row_matches(expected, actual)
            for expected, actual in zip(
                case.expected_rows,
                rows,
            )
        )

    else:

        matched = unordered_rows_match(
            case.expected_rows,
            rows,
        )

    if not matched:

        return False, "Returned values do not match."

    return True, "Execution results match benchmark."


def reference_candidate(
    case: SQLBenchmarkCase,
) -> SQLCandidate:
    """Return trusted reference SQL for offline replay."""

    return SQLCandidate(
        sql=REFERENCE_SQL[case.case_id],
    )


class SQLEvaluator:
    """Evaluate candidates through production SQL execution."""

    def __init__(
        self,
        dataframe: pd.DataFrame,
        candidate_generator: Callable[
            [SQLBenchmarkCase],
            SQLCandidate,
        ],
    ):

        self._dataframe = dataframe

        self._generator = candidate_generator

        self._execution = SQLExecutionService()

    @staticmethod
    def _elapsed_ms(started: float) -> float:

        return round(
            (perf_counter() - started) * 1000,
            3,
        )

    def evaluate(
        self,
        case: SQLBenchmarkCase,
    ) -> SQLCaseResult:

        started = perf_counter()

        try:

            candidate = self._generator(case)

        except Exception as error:

            return SQLCaseResult(
                case_id=case.case_id,
                status="generation_error",
                reason=(
                    "SQL generation failed: "
                    f"{type(error).__name__}"
                ),
                generated=False,
                executed=False,
                latency_ms=self._elapsed_ms(started),
            )

        metadata = {
            "provider": candidate.provider,
            "model": candidate.model,
            "total_tokens": candidate.total_tokens,
            "generation_latency_ms": (
                candidate.generation_latency_ms
            ),
        }

        if (
            candidate.status != "success"
            or not candidate.sql
        ):

            return SQLCaseResult(
                case_id=case.case_id,
                status="generation_incomplete",
                reason="No executable SQL was generated.",
                generated=False,
                executed=False,
                latency_ms=self._elapsed_ms(started),
                **metadata,
            )

        try:

            execution = self._execution.execute(
                sql=candidate.sql,
                dataframe=self._dataframe,
            )

        except Exception as error:

            return SQLCaseResult(
                case_id=case.case_id,
                status="execution_error",
                reason=(
                    "SQL validation or execution failed: "
                    f"{type(error).__name__}"
                ),
                generated=True,
                executed=False,
                latency_ms=self._elapsed_ms(started),
                **metadata,
            )

        matched, reason = compare_sql_result(
            case=case,
            columns=execution.columns,
            rows=execution.rows,
            truncated=execution.truncated,
        )

        return SQLCaseResult(
            case_id=case.case_id,
            status=(
                "passed"
                if matched
                else "incorrect"
            ),
            reason=reason,
            generated=True,
            executed=True,
            latency_ms=self._elapsed_ms(started),
            execution_latency_ms=(
                execution.execution_time_ms
            ),
            **metadata,
        )

    def evaluate_all(
        self,
        cases: Sequence[SQLBenchmarkCase],
    ) -> list[SQLCaseResult]:

        return [
            self.evaluate(case)
            for case in cases
        ]
