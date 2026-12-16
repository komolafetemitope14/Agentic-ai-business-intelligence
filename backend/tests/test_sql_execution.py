from datetime import date
from decimal import Decimal
from unittest.mock import patch

import pandas as pd
import pytest

from backend.app.schemas.sql_execution import (
    SQLExecutionErrorCode,
)
from backend.app.services.sql_execution import (
    SQLExecutionError,
    SQLExecutionService,
)


@pytest.fixture
def dataframe():
    return pd.DataFrame(
        {
            "product": ["Laptop", "Monitor", "Tablet"],
            "revenue": [1200, 350, 600],
            "profit": [300, 100, 200],
            "region": ["Lagos", "Abuja", "Lagos"],
        }
    )


@pytest.fixture
def service():
    return SQLExecutionService()


@pytest.mark.parametrize(
    "sql, expected",
    [
        (
            "SELECT SUM(revenue) FROM sales",
            2150,
        ),
        (
            "SELECT SUM(profit) FROM sales",
            600,
        ),
        (
            "SELECT COUNT(*) FROM sales",
            3,
        ),
        (
            "SELECT MAX(revenue) FROM sales",
            1200,
        ),
        (
            "SELECT SUM(revenue) FROM sales "
            "WHERE region = 'Lagos'",
            1800,
        ),
        (
            "WITH totals AS ("
            "SELECT SUM(revenue) AS amount FROM sales"
            ") SELECT amount FROM totals",
            2150,
        ),
    ],
)
def test_analytical_execution(
    service,
    dataframe,
    sql,
    expected,
):
    result = service.execute(sql, dataframe)

    assert result.rows == ((expected,),)
    assert result.row_count == 1
    assert result.truncated is False
    assert result.execution_time_ms >= 0


def test_grouped_results(service, dataframe):
    result = service.execute(
        "SELECT region, SUM(revenue) AS total "
        "FROM sales GROUP BY region "
        "ORDER BY total DESC",
        dataframe,
    )

    assert result.columns == ("region", "total")

    assert result.rows == (
        ("Lagos", 1800),
        ("Abuja", 350),
    )


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE sales",
        "DELETE FROM sales",
        "UPDATE sales SET revenue = 0",
        "SELECT salary FROM sales",
        "SELECT revenue FROM employees",
        "SELECT * FROM sales",
        "SELECT * FROM read_csv_auto('example.csv')",
        "SELECT getenv('EXAMPLE')",
        "SELECT 1; SELECT 2",
        "SELECT revenue FROM sales LIMIT 1001",
    ],
)
def test_unsafe_queries_rejected(
    service,
    dataframe,
    sql,
):
    with patch.object(
        service,
        "_execute_query",
    ) as execution:

        with pytest.raises(SQLExecutionError) as error:
            service.execute(sql, dataframe)

        assert error.value.code == (
            SQLExecutionErrorCode.VALIDATION_REJECTED
        )

        execution.assert_not_called()


def test_empty_results(service, dataframe):
    result = service.execute(
        "SELECT revenue FROM sales "
        "WHERE revenue < 0",
        dataframe,
    )

    assert result.rows == ()
    assert result.row_count == 0
    assert result.truncated is False


def test_result_row_limit(service):
    dataframe = pd.DataFrame(
        {"revenue": list(range(1500))}
    )

    result = service.execute(
        "SELECT revenue FROM sales "
        "ORDER BY revenue",
        dataframe,
    )

    assert result.row_count == 1000
    assert len(result.rows) == 1000
    assert result.truncated is True


def test_exact_row_limit(service):
    dataframe = pd.DataFrame(
        {"revenue": list(range(1000))}
    )

    result = service.execute(
        "SELECT revenue FROM sales",
        dataframe,
    )

    assert result.row_count == 1000
    assert result.truncated is False


def test_explicit_query_limit(service, dataframe):
    result = service.execute(
        "SELECT revenue FROM sales "
        "ORDER BY revenue DESC LIMIT 2",
        dataframe,
    )

    assert result.rows == ((1200,), (600,))
    assert result.truncated is False


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, None),
        ("Lagos", "Lagos"),
        (True, True),
        (123, 123),
        (12.5, 12.5),
        (float("nan"), None),
        (float("inf"), None),
        (Decimal("12.50"), "12.50"),
        (date(2026, 1, 1), "2026-01-01"),
    ],
)
def test_value_serialization(
    service,
    value,
    expected,
):
    assert service._serialize_value(value) == expected


def test_unsupported_value(service):
    with pytest.raises(SQLExecutionError) as error:
        service._serialize_value(object())

    assert error.value.code == (
        SQLExecutionErrorCode.RESULT_SERIALIZATION_FAILED
    )


def test_response_size_limit(service, dataframe):
    with patch.object(
        service,
        "MAX_RESULT_BYTES",
        10,
    ):
        with pytest.raises(SQLExecutionError) as error:
            service.execute(
                "SELECT product FROM sales",
                dataframe,
            )

    assert error.value.code == (
        SQLExecutionErrorCode.RESULT_SIZE_EXCEEDED
    )


def test_database_initialization_failure(service):
    with pytest.raises(SQLExecutionError) as error:
        service.execute(
            "SELECT 1",
            pd.DataFrame(),
        )

    assert error.value.code == (
        SQLExecutionErrorCode.DATABASE_INITIALIZATION_FAILED
    )


def test_database_execution_failure(
    service,
    dataframe,
):
    with pytest.raises(SQLExecutionError) as error:
        service.execute(
            "SELECT CAST(product AS INTEGER) FROM sales",
            dataframe,
        )

    assert error.value.code == (
        SQLExecutionErrorCode.QUERY_EXECUTION_FAILED
    )


@pytest.mark.parametrize(
    "timeout",
    [
        0,
        -1,
        31,
        float("nan"),
        float("inf"),
        True,
        "10",
    ],
)
def test_invalid_timeout(timeout):
    with pytest.raises(ValueError):
        SQLExecutionService(
            timeout_seconds=timeout
        )


def test_timeout(dataframe):
    service = SQLExecutionService(
        timeout_seconds=0.000001
    )

    with pytest.raises(SQLExecutionError) as error:
        service.execute(
            "SELECT SUM(revenue) FROM sales",
            dataframe,
        )

    assert error.value.code == (
        SQLExecutionErrorCode.QUERY_TIMEOUT
    )


def test_recovery_after_rejection(
    service,
    dataframe,
):
    with pytest.raises(SQLExecutionError):
        service.execute(
            "DELETE FROM sales",
            dataframe,
        )

    result = service.execute(
        "SELECT SUM(revenue) FROM sales",
        dataframe,
    )

    assert result.rows == ((2150,),)


def test_json_serialization(service, dataframe):
    result = service.execute(
        "SELECT SUM(revenue) AS total FROM sales",
        dataframe,
    )

    payload = result.model_dump(mode="json")

    assert payload["columns"] == ["total"]
    assert payload["rows"] == [[2150]]
    assert payload["row_count"] == 1
