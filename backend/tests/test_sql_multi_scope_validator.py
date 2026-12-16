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
)
from backend.app.services.sql_multi_scope_validator import (
    SQLMultiScopeValidator,
)
from backend.app.services.sql_operation_validator import (
    SQLOperationValidationError,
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
    return SQLMultiScopeValidator()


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

        "SELECT SUM(revenue) FROM sales",

        "WITH totals AS ("
        "SELECT SUM(revenue) AS amount FROM sales"
        ") SELECT amount FROM totals",

        "WITH totals AS ("
        "SELECT region, SUM(revenue) AS amount "
        "FROM sales GROUP BY region"
        ") SELECT region, amount FROM totals "
        "WHERE amount > 5000",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT totals.revenue FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT t.revenue FROM totals t",

        "WITH first_stage AS ("
        "SELECT region, revenue FROM sales"
        "), second_stage AS ("
        "SELECT region, SUM(revenue) AS amount "
        "FROM first_stage GROUP BY region"
        ") SELECT region, amount FROM second_stage",

        "SELECT source.amount FROM ("
        "SELECT revenue AS amount FROM sales"
        ") AS source",

        "SELECT outer_source.amount FROM ("
        "SELECT inner_source.amount FROM ("
        "SELECT revenue AS amount FROM sales"
        ") AS inner_source"
        ") AS outer_source",

        "WITH totals AS ("
        "SELECT region, SUM(revenue) AS amount "
        "FROM sales GROUP BY region"
        ") SELECT t.region, t.amount, "
        "f.revenue AS forecast_revenue "
        "FROM totals t JOIN forecasts f "
        "ON t.region = f.region",

        'WITH Totals AS ('
        'SELECT revenue AS Amount FROM sales'
        ') SELECT "AMOUNT" FROM TOTALS',

        "WITH totals AS ("
        "SELECT SUM(revenue) AS _col_0 FROM sales"
        ") SELECT _col_0 FROM totals",

        "WITH totals AS ("
        "SELECT COUNT(*) AS amount FROM sales"
        ") SELECT amount FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT SUM(revenue) FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue AS amount "
        "FROM totals ORDER BY amount",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT COUNT(*) FROM totals",

        "WITH targets AS ("
        "SELECT 5000 AS amount"
        ") SELECT amount FROM targets",

        "WITH first_stage AS ("
        "SELECT revenue FROM sales"
        "), second_stage AS ("
        "SELECT revenue AS amount FROM first_stage"
        ") SELECT amount FROM second_stage",

        "WITH totals AS ("
        "SELECT region, revenue FROM sales"
        ") SELECT a.region, a.revenue AS actual, "
        "b.revenue AS comparison "
        "FROM totals a JOIN totals b "
        "ON a.region = b.region",

        "WITH unused AS ("
        "SELECT revenue FROM sales"
        ") SELECT profit FROM sales",
    ],
)
def test_authorized_multi_scope_queries(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    assert validator.validate(statement, schema) is None

    assert statement == snapshot


@pytest.mark.parametrize(
    "sql",
    [
        "WITH totals AS ("
        "SELECT SUM(salary) AS amount FROM sales"
        ") SELECT amount FROM totals",

        "WITH totals AS ("
        "SELECT SUM(revenue) AS amount FROM sales"
        ") SELECT profit FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT totals.profit FROM totals",

        "SELECT source.profit FROM ("
        "SELECT revenue AS amount FROM sales"
        ") AS source",

        "WITH totals AS ("
        "SELECT region, revenue FROM sales"
        ") SELECT revenue FROM totals t "
        "JOIN forecasts f ON t.region = f.region",

        "WITH hidden AS ("
        "SELECT salary FROM sales"
        ") SELECT revenue FROM sales",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT salary FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue FROM totals "
        "WHERE profit > 100",

        "WITH totals AS ("
        "SELECT region, revenue FROM sales"
        ") SELECT region, SUM(revenue) AS amount "
        "FROM totals GROUP BY region "
        "HAVING SUM(profit) > 100",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue FROM totals ORDER BY salary",

        "WITH first_stage AS ("
        "SELECT revenue FROM sales"
        "), second_stage AS ("
        "SELECT profit FROM first_stage"
        ") SELECT profit FROM second_stage",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT sales.revenue FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue AS amount FROM totals "
        "WHERE amount > 100",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue AS amount, "
        "amount * 2 AS doubled FROM totals",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT SUM(revenue) FROM totals "
        "ORDER BY _col_0",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT ROW_NUMBER() OVER "
        "(ORDER BY profit) AS rn FROM totals",
    ],
)
def test_unauthorized_multi_scope_columns(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    with pytest.raises(SQLColumnValidationError) as error:
        validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )

    assert statement == snapshot


@pytest.mark.parametrize(
    "sql",
    [
        "WITH totals AS ("
        "SELECT revenue AS amount, profit AS AMOUNT "
        "FROM sales"
        ") SELECT amount FROM totals",

        "WITH totals AS ("
        "SELECT SUM(revenue) FROM sales"
        ") SELECT _col_0 FROM totals",

        "WITH totals AS ("
        "SELECT COUNT(*) FROM sales"
        ") SELECT _col_0 FROM totals",

        "WITH totals(amount) AS ("
        "SELECT revenue FROM sales"
        ") SELECT amount FROM totals",

        "SELECT source.amount FROM ("
        "SELECT revenue FROM sales"
        ") AS source(amount)",

        "WITH totals AS ("
        "SELECT * FROM sales"
        ") SELECT revenue FROM totals",

        "WITH totals AS ("
        "SELECT sales.* FROM sales"
        ") SELECT revenue FROM totals",

        "WITH totals AS ("
        "SELECT COLUMNS('.*') FROM sales"
        ") SELECT revenue FROM totals",

        "WITH sales AS ("
        "SELECT region FROM forecasts"
        ") SELECT region FROM sales",

        "WITH SALES AS ("
        "SELECT region FROM forecasts"
        ") SELECT region FROM SALES",

        "SELECT s.region FROM sales s "
        "WHERE EXISTS ("
        "SELECT 1 FROM forecasts f "
        "WHERE f.region = s.region"
        ")",

        "SELECT ("
        "SELECT MAX(revenue) FROM sales"
        ") AS amount",

        "SELECT revenue FROM sales "
        "WHERE revenue > ("
        "SELECT AVG(revenue) FROM forecasts"
        ")",

        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT * FROM totals",

        "WITH totals AS ("
        "SELECT region, revenue FROM sales"
        ") SELECT t.region FROM totals t "
        "JOIN forecasts f USING (region)",

        "WITH totals AS ("
        "SELECT region, revenue FROM sales"
        ") SELECT t.region FROM totals t "
        "NATURAL JOIN forecasts f",
    ],
)
def test_unsupported_multi_scope_structures(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    with pytest.raises(SQLColumnValidationError) as error:
        validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )

    assert statement == snapshot


def test_unauthorized_physical_table(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT salary FROM employees"
        ") SELECT salary FROM totals"
    )

    with pytest.raises(SQLTableValidationError):
        validator.validate(statement, schema)


def test_recursive_cte_is_rejected(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "WITH RECURSIVE numbers(n) AS ("
        "SELECT 1 UNION ALL "
        "SELECT n + 1 FROM numbers WHERE n < 5"
        ") SELECT n FROM numbers"
    )

    with pytest.raises(SQLOperationValidationError):
        validator.validate(statement, schema)


def test_destructive_operation_is_rejected(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "DELETE FROM sales"
    )

    with pytest.raises(SQLOperationValidationError):
        validator.validate(statement, schema)


def test_normalization_preserves_literals(
    parser,
    validator,
):
    statement = parser.parse(
        "WITH Totals AS ("
        "SELECT Revenue, 'LAGOS' AS Label FROM Sales"
        ") SELECT Label FROM Totals"
    )

    snapshot = statement.copy()

    normalized = validator._normalize_statement(
        statement
    )

    assert statement == snapshot

    literals = [
        literal.this
        for literal in normalized.find_all(exp.Literal)
        if literal.is_string
    ]

    assert literals == ["LAGOS"]

    identifiers = [
        identifier.this
        for identifier in normalized.find_all(
            exp.Identifier
        )
    ]

    assert "totals" in identifiers
    assert "revenue" in identifiers
    assert "sales" in identifiers


def test_local_columns_exclude_nested_columns(
    parser,
    validator,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue AS amount FROM totals"
    )

    cte = next(statement.find_all(exp.CTE))

    outer_columns = validator._get_local_columns(
        statement
    )

    inner_columns = validator._get_local_columns(
        cte.this
    )

    assert len(outer_columns) == 1
    assert len(inner_columns) == 1

    assert outer_columns[0] is not inner_columns[0]


def test_optimizer_not_called_for_unauthorized_cte(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT salary AS amount FROM sales"
        ") SELECT amount FROM totals"
    )

    with patch.object(
        validator,
        "_qualify_statement",
    ) as optimizer:

        with pytest.raises(SQLColumnValidationError):
            validator.validate(statement, schema)

        optimizer.assert_not_called()


def test_optimizer_not_called_for_unnamed_output(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT SUM(revenue) FROM sales"
        ") SELECT _col_0 FROM totals"
    )

    with patch.object(
        validator,
        "_qualify_statement",
    ) as optimizer:

        with pytest.raises(SQLColumnValidationError):
            validator.validate(statement, schema)

        optimizer.assert_not_called()


def test_optimizer_cannot_introduce_unknown_column(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT revenue AS amount FROM sales"
        ") SELECT amount FROM totals"
    )

    rewritten = parser.parse(
        "WITH totals AS ("
        "SELECT sales.salary AS amount FROM sales"
        ") SELECT totals.amount AS amount FROM totals"
    )

    with patch.object(
        validator,
        "_qualify_statement",
        return_value=rewritten,
    ):

        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )


def test_optimizer_cannot_rename_intermediate_contract(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT revenue AS amount FROM sales"
        ") SELECT amount FROM totals"
    )

    rewritten = parser.parse(
        "WITH totals AS ("
        "SELECT sales.revenue AS changed FROM sales"
        ") SELECT totals.changed AS amount FROM totals"
    )

    with patch.object(
        validator,
        "_qualify_statement",
        return_value=rewritten,
    ):

        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_missing_scopes_fail_closed(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch(
        "backend.app.services.sql_multi_scope_validator."
        "traverse_scope",
        return_value=[],
    ):

        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_recursion_error_is_normalized(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch.object(
        validator,
        "_discover_scopes",
        side_effect=RecursionError,
    ):

        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED
    )


def test_unexpected_error_is_normalized(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch.object(
        validator,
        "_discover_scopes",
        side_effect=RuntimeError("Internal diagnostic"),
    ):

        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert error.value.code == (
        SQLValidationErrorCode.VALIDATION_FAILED
    )

    assert "Internal diagnostic" not in str(error.value)


def test_recovery_after_authorization_failure(
    parser,
    validator,
    schema,
):
    invalid = parser.parse(
        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT profit FROM totals"
    )

    valid = parser.parse(
        "WITH totals AS ("
        "SELECT revenue FROM sales"
        ") SELECT revenue FROM totals"
    )

    with pytest.raises(SQLColumnValidationError):
        validator.validate(invalid, schema)

    assert validator.validate(valid, schema) is None
