from unittest.mock import patch

import pytest

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)
from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
)
from backend.app.services.sql_validation import (
    SQLValidationService,
)


@pytest.fixture
def schema():
    return DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="order_id",
                        data_type="BIGINT",
                    ),
                    ColumnSchema(
                        column_name="region",
                        data_type="VARCHAR",
                    ),
                    ColumnSchema(
                        column_name="revenue",
                        data_type="BIGINT",
                    ),
                    ColumnSchema(
                        column_name="profit",
                        data_type="BIGINT",
                    ),
                    ColumnSchema(
                        column_name="order_date",
                        data_type="VARCHAR",
                    ),
                ),
            ),
        ),
    )


@pytest.fixture
def validator():
    return SQLValidationService()


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT revenue FROM sales",
        "SELECT SUM(revenue) FROM sales",
        "SELECT AVG(profit) FROM sales",
        "SELECT COUNT(*) FROM sales",
        "SELECT COUNT(DISTINCT order_id) FROM sales",
        "SELECT MIN(revenue), MAX(revenue) FROM sales",
        "SELECT COALESCE(SUM(revenue), 0) FROM sales",
        "SELECT ROUND(AVG(revenue), 2) FROM sales",
        "SELECT 100.0 * SUM(profit) / "
        "NULLIF(SUM(revenue), 0) AS margin FROM sales",
        "SELECT region, SUM(revenue) AS total "
        "FROM sales GROUP BY region ORDER BY total DESC",
        "SELECT revenue FROM sales "
        "WHERE region = 'Lagos'",
        "SELECT revenue FROM sales "
        "ORDER BY revenue DESC LIMIT 10",
        "SELECT revenue FROM sales LIMIT 10 OFFSET 5",
        "SELECT LOWER(region) AS area FROM sales",
        "SELECT CAST(order_date AS DATE) FROM sales",
        "SELECT DATE_TRUNC('month', "
        "CAST(order_date AS DATE)) AS month FROM sales",
        "SELECT CASE WHEN revenue > 100 "
        "THEN 'high' ELSE 'low' END AS band FROM sales",
        "WITH totals AS ("
        "SELECT SUM(revenue) AS amount FROM sales"
        ") SELECT amount FROM totals",
        "SELECT t.amount FROM "
        "(SELECT revenue AS amount FROM sales) t",
        "SELECT ROW_NUMBER() OVER "
        "(ORDER BY revenue DESC) AS rn FROM sales",
    ],
)
def test_valid_analytical_queries(
    validator,
    schema,
    sql,
):
    result = validator.validate(sql, schema)

    assert result.is_valid, result.violations
    assert result.normalized_sql == sql
    assert result.violations == ()


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "SELECT",
        "SELECT revenue FROM sales; DROP TABLE sales",
        "DROP TABLE sales",
        "DELETE FROM sales",
        "UPDATE sales SET revenue = 0",
        "CREATE TABLE example AS SELECT 1",
        "SELECT salary FROM sales",
        "SELECT revenue FROM employees",
        "SELECT * FROM sales",
        "SELECT * FROM read_csv_auto('example.csv')",
        "SELECT * FROM read_parquet('example.parquet')",
        "SELECT * FROM read_json_auto('example.json')",
        "SELECT * FROM 'example.csv'",
        "SELECT * FROM glob('*')",
        "SELECT getenv('EXAMPLE_VARIABLE')",
        "SELECT query('SELECT 1')",
        "SELECT unknown_function(revenue) FROM sales",
        "SELECT random()",
        "SELECT repeat('x', 1000000)",
        "SELECT revenue FROM sales LIMIT 1001",
        "SELECT revenue FROM sales OFFSET 10001",
        "SELECT revenue FROM sales LIMIT 1 + 2",
        "SELECT revenue FROM sales LIMIT -1",
        "SELECT a.revenue FROM sales a CROSS JOIN sales b",
        "SELECT a.revenue FROM sales a, sales b",
        "SELECT revenue FROM sales "
        "UNION SELECT profit FROM sales",
        "WITH t AS (SELECT revenue FROM sales) "
        "SELECT profit FROM t",
        "WITH hidden AS (SELECT salary FROM sales) "
        "SELECT revenue FROM sales",
    ],
)
def test_invalid_queries(
    validator,
    schema,
    sql,
):
    result = validator.validate(sql, schema)

    assert result.is_invalid
    assert result.normalized_sql is None
    assert result.violation_count >= 1


def test_query_complexity_limit(
    validator,
    schema,
):
    sql = "SELECT " + ", ".join(
        f"{number} AS value_{number}"
        for number in range(300)
    )

    result = validator.validate(sql, schema)

    assert result.is_invalid
    assert result.violations[0].code == (
        SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED
    )


def test_explicit_limit_boundary(
    validator,
    schema,
):
    result = validator.validate(
        "SELECT revenue FROM sales LIMIT 1000",
        schema,
    )

    assert result.is_valid


def test_empty_schema(validator):
    result = validator.validate(
        "SELECT 1",
        DatabaseSchema(),
    )

    assert result.is_invalid
    assert result.violations[0].code == (
        SQLValidationErrorCode.INVALID_SCHEMA
    )


def test_unexpected_failure_is_safe(
    validator,
    schema,
):
    with patch.object(
        validator._safety_policy,
        "validate",
        side_effect=RuntimeError("Internal details"),
    ):
        result = validator.validate(
            "SELECT revenue FROM sales",
            schema,
        )

    assert result.is_invalid
    assert result.normalized_sql is None
    assert result.violations[0].code == (
        SQLValidationErrorCode.VALIDATION_FAILED
    )

    assert "Internal details" not in str(result)


def test_recovery_after_rejection(
    validator,
    schema,
):
    invalid = validator.validate(
        "SELECT salary FROM sales",
        schema,
    )

    valid = validator.validate(
        "SELECT SUM(revenue) FROM sales",
        schema,
    )

    assert invalid.is_invalid
    assert valid.is_valid
