from unittest.mock import patch

import pytest
from sqlglot import exp

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)
from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
)
from backend.app.services.sql_column_validator import (
    SQLColumnValidationError,
    SQLColumnValidator,
)
from backend.app.services.sql_parser import SQLParserService
from backend.app.services.sql_table_validator import (
    SQLTableValidationError,
)


@pytest.fixture
def parser():
    return SQLParserService()


@pytest.fixture
def validator():
    return SQLColumnValidator()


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
                ),
            ),
            TableSchema(
                table_name="forecasts",
                columns=(
                    ColumnSchema(
                        column_name="forecast_id",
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
                ),
            ),
        ),
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT revenue FROM sales",
        "SELECT region, revenue FROM sales",
        "SELECT SUM(revenue) FROM sales",
        "SELECT revenue - profit AS difference FROM sales",
        "SELECT sales.revenue FROM sales",
        "SELECT s.revenue FROM sales AS s",
        "SELECT REVENUE FROM SALES",
        'SELECT "REVENUE" FROM "SALES"',
        "SELECT S.REVENUE FROM sales AS s",
        "SELECT COUNT(*) FROM sales",
        "SELECT COUNT(DISTINCT order_id) FROM sales",
        "SELECT 1 AS value",
        "SELECT revenue FROM sales WHERE revenue > 100",
        "SELECT revenue FROM sales ORDER BY revenue",
        "SELECT SUM(revenue) AS total FROM sales ORDER BY total",
        "SELECT SUM(revenue) AS total FROM sales ORDER BY total DESC",
        "SELECT region, SUM(revenue) AS total FROM sales "
        "GROUP BY region HAVING SUM(revenue) > 100",
        "SELECT region, SUM(revenue) AS total FROM sales "
        "GROUP BY region HAVING total > 100",
        "SELECT SUM(profit) AS revenue FROM sales "
        "HAVING SUM(revenue) > 100",
        "SELECT s.revenue AS actual, f.revenue AS forecast "
        "FROM sales s JOIN forecasts f ON s.region = f.region",
        "SELECT profit FROM sales s JOIN forecasts f "
        "ON s.region = f.region",
        "SELECT region, ROW_NUMBER() OVER "
        "(ORDER BY revenue) AS rn FROM sales QUALIFY rn = 1",
        "SELECT 'REVENUE' AS label, revenue FROM sales "
        "WHERE region = 'Lagos'",
        "SELECT COALESCE(SUM(revenue), 0) AS total FROM sales",
        "SELECT 100.0 * SUM(profit) / "
        "NULLIF(SUM(revenue), 0) AS margin FROM sales",
    ],
)
def test_authorized_columns(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)

    assert validator.validate(statement, schema) is None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT salary FROM sales",
        "SELECT sales.salary FROM sales",
        "SELECT unknown.revenue FROM sales",
        "SELECT SUM(salary) FROM sales",
        "SELECT revenue FROM sales WHERE salary > 100",
        "SELECT SUM(revenue) FROM sales GROUP BY salary",
        "SELECT revenue FROM sales ORDER BY salary",
        "SELECT region, SUM(revenue) FROM sales "
        "GROUP BY region HAVING SUM(salary) > 100",
        "SELECT region, SUM(revenue) FROM sales "
        "GROUP BY region HAVING SUM(sales.salary) > 100",
        "SELECT SUM(revenue) AS total FROM sales "
        "HAVING SUM(total) > 100",
        "SELECT revenue FROM sales s JOIN forecasts f "
        "ON s.region = f.region",
        "SELECT f.profit FROM sales s JOIN forecasts f "
        "ON s.region = f.region",
        "SELECT s.revenue FROM sales s JOIN forecasts f "
        "ON s.salary = f.region",
        "SELECT revenue",
        "SELECT rowid FROM sales",
        "SELECT ROW_NUMBER() OVER (ORDER BY salary) FROM sales",
        "SELECT region, ROW_NUMBER() OVER "
        "(ORDER BY revenue) AS rn FROM sales QUALIFY salary = 1",
        "SELECT SUM(revenue) AS total FROM sales "
        "ORDER BY salary",
    ],
)
def test_unauthorized_columns(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)

    with pytest.raises(SQLColumnValidationError) as error:
        validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM sales",
        "SELECT s.* FROM sales s",
        "SELECT * EXCLUDE (profit) FROM sales",
        "SELECT * REPLACE (revenue * 2 AS revenue) FROM sales",
        "SELECT COLUMNS('.*') FROM sales",
        "SELECT revenue AS amount, profit AS amount FROM sales",
        "SELECT s.revenue, f.revenue FROM sales s "
        "JOIN forecasts f ON s.region = f.region",
        "SELECT region FROM sales JOIN forecasts USING (region)",
        "SELECT sales.region FROM sales NATURAL JOIN forecasts",
        "SELECT amount FROM sales AS s(id, area, amount, gain)",
        "WITH totals AS (SELECT SUM(revenue) AS amount FROM sales) "
        "SELECT amount FROM totals",
        "SELECT source.amount FROM "
        "(SELECT revenue AS amount FROM sales) AS source",
        "SELECT s.region FROM sales s WHERE EXISTS "
        "(SELECT 1 FROM forecasts f WHERE f.region = s.region)",
        "WITH totals AS (SELECT SUM(revenue) AS amount FROM sales "
        "HAVING SUM(salary) > 100) SELECT amount FROM totals",
        "SELECT source.total FROM "
        "(SELECT SUM(revenue) AS total FROM sales "
        "HAVING SUM(salary) > 100) AS source",
    ],
)
def test_unsupported_column_structures(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)

    with pytest.raises(SQLColumnValidationError) as error:
        validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_unauthorized_table_rejected(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT salary FROM employees"
    )

    with pytest.raises(SQLTableValidationError):
        validator.validate(statement, schema)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT revenue FROM sales",
        "SELECT salary FROM sales",
        "SELECT SUM(revenue) AS total FROM sales "
        "ORDER BY total",
        "SELECT SUM(revenue) FROM sales "
        "HAVING SUM(salary) > 100",
    ],
)
def test_original_ast_preserved(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    try:
        validator.validate(statement, schema)

    except SQLColumnValidationError:
        pass

    assert statement == snapshot


def test_string_literals_preserved(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT 'REVENUE' AS label, revenue FROM sales "
        "WHERE region = 'Lagos'"
    )

    before = [
        node.this
        for node in statement.find_all(exp.Literal)
        if node.is_string
    ]

    validator.validate(statement, schema)

    after = [
        node.this
        for node in statement.find_all(exp.Literal)
        if node.is_string
    ]

    assert before == after
    assert sorted(after) == ["Lagos", "REVENUE"]


def test_error_contract():
    error = SQLColumnValidationError(
        SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
        "SQL references an unauthorized column.",
    )

    assert error.code == SQLValidationErrorCode.UNAUTHORIZED_COLUMN

    assert error.message == (
        "SQL references an unauthorized column."
    )

    assert error.to_dict() == {
        "code": "unauthorized_column",
        "message": "SQL references an unauthorized column.",
    }


def test_unexpected_qualification_failure(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        side_effect=RuntimeError("Sensitive internal details"),
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.VALIDATION_FAILED
    )

    assert "Sensitive internal details" not in str(error.value)


def test_qualification_recursion_failure(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        side_effect=RecursionError,
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED
    )


def test_independent_audit_rejects_unresolved_column(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    qualified = parser.parse(
        "SELECT sales.revenue AS revenue FROM sales "
        "HAVING SUM(salary) > 100"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        return_value=qualified,
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )


def test_independent_audit_rejects_unknown_qualified_column(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    qualified = parser.parse(
        "SELECT sales.salary AS salary FROM sales"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        return_value=qualified,
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )


def test_recovery_after_rejection(
    parser,
    validator,
    schema,
):
    invalid = parser.parse(
        "SELECT salary FROM sales"
    )

    valid = parser.parse(
        "SELECT revenue FROM sales"
    )

    with pytest.raises(SQLColumnValidationError):
        validator.validate(invalid, schema)

    assert validator.validate(valid, schema) is None


def test_schema_isolation(
    parser,
    validator,
    schema,
):
    alternative_schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="salary",
                        data_type="BIGINT",
                    ),
                ),
            ),
        ),
    )

    statement = parser.parse(
        "SELECT salary FROM sales"
    )

    validator.validate(statement, alternative_schema)

    with pytest.raises(SQLColumnValidationError):
        validator.validate(statement, schema)
