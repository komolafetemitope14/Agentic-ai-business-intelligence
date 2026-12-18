import pandas as pd
import pytest

from backend.evaluation.benchmark import (
    SQLBenchmarkCase,
    load_benchmark,
)

from backend.evaluation.sql_evaluator import (
    SQLCandidate,
    SQLEvaluator,
    compare_sql_result,
    reference_candidate,
    scalar_matches,
)


@pytest.fixture(scope="module")
def benchmark():

    return load_benchmark()


@pytest.fixture(scope="module")
def dataframe(benchmark):

    return pd.read_csv(
        benchmark.dataset_path
    )


@pytest.fixture
def revenue_case(benchmark):

    return benchmark.sql_cases[0]


def test_reference_replay(
    benchmark,
    dataframe,
):

    evaluator = SQLEvaluator(
        dataframe,
        reference_candidate,
    )

    results = evaluator.evaluate_all(
        benchmark.sql_cases
    )

    assert len(results) == 8

    assert all(
        result.status == "passed"
        for result in results
    ), results

    assert all(
        result.executed
        for result in results
    )


def test_integer_float_equivalence():

    assert scalar_matches(
        33820,
        33820.0,
    )


def test_numeric_tolerance():

    assert scalar_matches(
        26.61,
        26.61000001,
    )


def test_incorrect_numeric_value():

    assert not scalar_matches(
        26.61,
        26.62,
    )


def test_boolean_numeric_distinction():

    assert not scalar_matches(
        True,
        1,
    )


def test_string_numeric_distinction():

    assert not scalar_matches(
        "33820",
        33820,
    )


def test_non_finite_values():

    assert not scalar_matches(
        33820,
        float("nan"),
    )

    assert not scalar_matches(
        33820,
        float("inf"),
    )


def test_null_values():

    assert scalar_matches(
        None,
        None,
    )

    assert not scalar_matches(
        None,
        0,
    )


def test_unordered_rows():

    case = SQLBenchmarkCase(
        case_id="sql-999",
        question="Return values.",
        expected_columns=["value"],
        expected_rows=[[1], [2], [2]],
        ordered=False,
    )

    matched, _ = compare_sql_result(
        case,
        ["value"],
        [[2], [1], [2]],
    )

    assert matched


def test_duplicate_row_multiplicity():

    case = SQLBenchmarkCase(
        case_id="sql-999",
        question="Return values.",
        expected_columns=["value"],
        expected_rows=[[1], [2], [2]],
        ordered=False,
    )

    matched, _ = compare_sql_result(
        case,
        ["value"],
        [[1], [1], [2]],
    )

    assert not matched


def test_ordered_rows():

    case = SQLBenchmarkCase(
        case_id="sql-999",
        question="Return ordered values.",
        expected_columns=["value"],
        expected_rows=[[1], [2]],
        ordered=True,
    )

    matched, _ = compare_sql_result(
        case,
        ["value"],
        [[2], [1]],
    )

    assert not matched


def test_incorrect_columns(revenue_case):

    matched, _ = compare_sql_result(
        revenue_case,
        ["total_profit"],
        [[33820]],
    )

    assert not matched


def test_column_case_normalization(revenue_case):

    matched, _ = compare_sql_result(
        revenue_case,
        ["TOTAL_REVENUE"],
        [[33820]],
    )

    assert matched


def test_truncated_result(revenue_case):

    matched, _ = compare_sql_result(
        revenue_case,
        ["total_revenue"],
        [[33820]],
        truncated=True,
    )

    assert not matched


def test_missing_rows(revenue_case):

    matched, _ = compare_sql_result(
        revenue_case,
        ["total_revenue"],
        [],
    )

    assert not matched


def test_incorrect_sql_result(
    revenue_case,
    dataframe,
):

    evaluator = SQLEvaluator(
        dataframe,
        lambda case: SQLCandidate(
            sql=(
                "SELECT SUM(profit) AS total_revenue "
                "FROM sales"
            )
        ),
    )

    result = evaluator.evaluate(
        revenue_case
    )

    assert result.status == "incorrect"

    assert result.generated

    assert result.executed


def test_unsafe_sql_rejected(
    revenue_case,
    dataframe,
):

    evaluator = SQLEvaluator(
        dataframe,
        lambda case: SQLCandidate(
            sql="DROP TABLE sales"
        ),
    )

    result = evaluator.evaluate(
        revenue_case
    )

    assert result.status == "execution_error"

    assert not result.executed


def test_incomplete_generation(
    revenue_case,
    dataframe,
):

    evaluator = SQLEvaluator(
        dataframe,
        lambda case: SQLCandidate(
            sql=None,
            status="clarification_required",
        ),
    )

    result = evaluator.evaluate(
        revenue_case
    )

    assert result.status == "generation_incomplete"

    assert not result.generated

    assert not result.executed


def test_generation_error_is_sanitized(
    revenue_case,
    dataframe,
):

    def failing_generator(case):

        raise RuntimeError(
            "private-provider-information"
        )

    evaluator = SQLEvaluator(
        dataframe,
        failing_generator,
    )

    result = evaluator.evaluate(
        revenue_case
    )

    assert result.status == "generation_error"

    assert (
        "private-provider-information"
        not in result.reason
    )
