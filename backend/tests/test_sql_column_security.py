from types import SimpleNamespace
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
        "SELECT SUM(revenue) FROM sales ORDER BY _col_0",
        "SELECT revenue - profit FROM sales ORDER BY _col_0",
        "SELECT COUNT(*) FROM sales ORDER BY _col_0",
        "SELECT SUM(revenue) FROM sales ORDER BY _COL_0",
        'SELECT SUM(revenue) FROM sales ORDER BY "_col_0"',
        "SELECT SUM(revenue) FROM sales HAVING _col_0 > 100",
        "SELECT revenue AS amount FROM sales WHERE amount > 100",
        "SELECT revenue AS amount, "
        "amount * 2 AS doubled FROM sales",
        "SELECT revenue AS amount, ROW_NUMBER() OVER "
        "(ORDER BY amount) AS rn FROM sales",
        "SELECT s.region AS area FROM sales s "
        "JOIN forecasts f ON area = f.region",
        "SELECT SUM(revenue) FILTER "
        "(WHERE salary > 100) FROM sales",
        "SELECT CASE WHEN salary > 100 "
        "THEN revenue ELSE profit END FROM sales",
        "SELECT STRING_AGG(region, ',' "
        "ORDER BY salary) FROM sales",
        "SELECT SUM(revenue) OVER "
        "(PARTITION BY salary) FROM sales",
        "SELECT salary AS salary FROM sales ORDER BY salary",
        "SELECT amount AS amount FROM sales",
        "SELECT sales.salary FROM sales",
        "SELECT unknown.revenue FROM sales",
        "SELECT rowid FROM sales",
        "SELECT revenue FROM sales s JOIN forecasts f "
        "ON s.region = f.region",
    ],
)
def test_original_unauthorized_references(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    with pytest.raises(SQLColumnValidationError) as error:
        validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )

    assert statement == snapshot


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT SUM(revenue) AS _col_0 "
        "FROM sales ORDER BY _col_0",
        "SELECT revenue - profit AS _col_0 "
        "FROM sales ORDER BY _col_0",
        "SELECT COUNT(*) AS _col_0 "
        "FROM sales ORDER BY _col_0",
        "SELECT SUM(revenue) AS total "
        "FROM sales ORDER BY total",
        "SELECT SUM(revenue) AS total "
        "FROM sales HAVING total > 100",
        "SELECT SUM(profit) AS revenue FROM sales "
        "HAVING SUM(revenue) > 100",
        "SELECT region AS area, SUM(revenue) AS total "
        "FROM sales GROUP BY area",
        "SELECT region, ROW_NUMBER() OVER "
        "(ORDER BY revenue) AS rn "
        "FROM sales QUALIFY rn = 1",
        "SELECT revenue FROM sales ORDER BY revenue",
        'SELECT "REVENUE" FROM "SALES"',
        "SELECT 'salary' AS label, revenue FROM sales",
        "SELECT revenue AS amount FROM sales "
        "WHERE revenue > 100",
    ],
)
def test_original_authorized_references(
    parser,
    validator,
    schema,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    assert validator.validate(statement, schema) is None

    assert statement == snapshot


def test_optimizer_not_called_for_unauthorized_reference(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT SUM(revenue) FROM sales ORDER BY _col_0"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify"
    ) as optimizer:

        with pytest.raises(SQLColumnValidationError):
            validator.validate(statement, schema)

        optimizer.assert_not_called()


def test_optimizer_cannot_remove_unauthorized_reference(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT salary FROM sales"
    )

    rewritten = parser.parse(
        "SELECT sales.revenue AS revenue FROM sales"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        return_value=rewritten,
    ) as optimizer:

        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

        optimizer.assert_not_called()

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )


def test_optimizer_cannot_introduce_unauthorized_column(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    rewritten = parser.parse(
        "SELECT sales.salary AS salary FROM sales"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        return_value=rewritten,
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_COLUMN
    )


def test_generated_style_physical_column_is_authorized(
    parser,
    validator,
):
    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="_col_0",
                        data_type="BIGINT",
                    ),
                ),
            ),
        ),
    )

    statement = parser.parse(
        "SELECT _col_0 FROM sales"
    )

    assert validator.validate(statement, schema) is None


def test_duplicate_original_output_names(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue AS amount, profit AS AMOUNT FROM sales"
    )

    with pytest.raises(SQLColumnValidationError) as error:
        validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_anonymous_dynamic_column_function(
    validator,
):
    statement = exp.Select(
        expressions=[
            exp.Anonymous(
                this="COLUMNS",
                expressions=[
                    exp.Literal.string(".*")
                ],
            )
        ]
    )

    with pytest.raises(SQLColumnValidationError) as error:
        validator._validate_supported_structure(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_missing_column_scope(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    mapping = validator._build_schema_mapping(schema)

    with patch(
        "backend.app.services.sql_column_validator.traverse_scope",
        return_value=[],
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator._get_source_columns(
                statement,
                mapping,
            )

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_unsupported_column_source(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    mapping = validator._build_schema_mapping(schema)

    scope = SimpleNamespace(
        expression=statement,
        selected_sources={
            "source": (None, object())
        },
    )

    with patch(
        "backend.app.services.sql_column_validator.traverse_scope",
        return_value=[scope],
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator._get_source_columns(
                statement,
                mapping,
            )

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_unauthorized_source_after_qualification(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    rewritten = parser.parse(
        "SELECT employees.salary AS salary FROM employees"
    )

    with patch(
        "backend.app.services.sql_column_validator.qualify",
        return_value=rewritten,
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator.validate(statement, schema)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNAUTHORIZED_TABLE
    )


def test_duplicate_normalized_source_aliases(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    mapping = validator._build_schema_mapping(schema)

    scope = SimpleNamespace(
        expression=statement,
        selected_sources={
            "s": (None, exp.to_table("sales")),
            "S": (None, exp.to_table("forecasts")),
        },
    )

    with patch(
        "backend.app.services.sql_column_validator.traverse_scope",
        return_value=[scope],
    ):
        with pytest.raises(SQLColumnValidationError) as error:
            validator._get_source_columns(
                statement,
                mapping,
            )

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_window_order_is_not_top_level_order(
    parser,
    validator,
):
    statement = parser.parse(
        "SELECT ROW_NUMBER() OVER "
        "(ORDER BY amount) AS amount FROM sales"
    )

    column = next(statement.find_all(exp.Column))

    assert not validator._is_order_by_alias(
        column,
        statement,
        {"amount"},
    )


def test_unsupported_qualified_column_structure(
    parser,
    validator,
    schema,
):
    statement = parser.parse(
        "SELECT main.sales.revenue FROM sales"
    )

    mapping = validator._build_schema_mapping(schema)

    with pytest.raises(SQLColumnValidationError) as error:
        validator._audit_columns(
            statement,
            mapping,
        )

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_recovery_after_original_authorization_failure(
    parser,
    validator,
    schema,
):
    invalid = parser.parse(
        "SELECT SUM(revenue) FROM sales ORDER BY _col_0"
    )

    valid = parser.parse(
        "SELECT SUM(revenue) AS total FROM sales"
    )

    with pytest.raises(SQLColumnValidationError):
        validator.validate(invalid, schema)

    assert validator.validate(valid, schema) is None
