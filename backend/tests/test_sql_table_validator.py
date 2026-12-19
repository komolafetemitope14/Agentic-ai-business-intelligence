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
from backend.app.services.sql_parser import (
    SQLParserService,
)
from backend.app.services.sql_table_validator import (
    SQLTableValidationError,
    SQLTableValidator,
)


@pytest.fixture
def parser():

    return SQLParserService()


@pytest.fixture
def validator():

    return SQLTableValidator()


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


def test_error_contract():

    error = SQLTableValidationError(
        SQLValidationErrorCode.UNAUTHORIZED_TABLE,
        "SQL references an unauthorized table.",
    )

    assert error.to_dict() == {
        "code": "unauthorized_table",
        "message": "SQL references an unauthorized table.",
    }

    assert str(error) == error.message


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1;",
        "SELECT * FROM sales;",
        "SELECT revenue FROM sales;",
        "SELECT SUM(revenue) FROM sales;",
        "SELECT * FROM forecasts;",
        "SELECT * FROM SALES;",
        "SELECT * FROM Sales;",
        'SELECT * FROM "sales";',
        'SELECT * FROM "SALES";',
        "SELECT s.revenue FROM sales AS s;",
        "SELECT s.revenue FROM sales s;",
        (
            "SELECT s.revenue, f.revenue "
            "FROM sales s JOIN forecasts f "
            "ON s.region = f.region;"
        ),
        (
            "SELECT a.revenue FROM sales a "
            "JOIN sales b ON a.order_id = b.order_id;"
        ),
        (
            "SELECT * FROM sales "
            "WHERE region = 'employees';"
        ),
        "SELECT 'FROM employees';",
    ],
)
def test_allow_authorized_tables(
    parser,
    validator,
    schema,
    sql,
):

    validator.validate(
        parser.parse(sql),
        schema,
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM employees;",
        "SELECT * FROM users;",
        "SELECT * FROM customers;",
        "SELECT * FROM unknown_table;",
        "SELECT * FROM EMPLOYEES;",
        'SELECT * FROM "employees";',
        "SELECT * FROM employees AS sales;",
        "SELECT * FROM sales JOIN employees ON TRUE;",
        "SELECT * FROM employees JOIN sales ON TRUE;",
        "SELECT * FROM sales_backup;",
        "SELECT * FROM sqlite_master;",
        "SELECT * FROM duckdb_tables;",
    ],
)
def test_reject_unauthorized_tables(
    parser,
    validator,
    schema,
    sql,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse(sql),
            schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_TABLE
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM information_schema.tables;",
        "SELECT * FROM information_schema.columns;",
        "SELECT * FROM pg_catalog.pg_tables;",
        "SELECT * FROM main.sales;",
        "SELECT * FROM other.sales;",
        "SELECT * FROM database.main.sales;",
        'SELECT * FROM "main"."sales";',
        (
            "WITH totals AS "
            "(SELECT * FROM sales) "
            "SELECT * FROM main.totals;"
        ),
    ],
)
def test_reject_qualified_tables(
    parser,
    validator,
    schema,
    sql,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse(sql),
            schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_TABLE
    )


@pytest.mark.parametrize(
    "sql",
    [
        (
            "WITH totals AS "
            "(SELECT SUM(revenue) AS total FROM sales) "
            "SELECT total FROM totals;"
        ),
        (
            "WITH first_cte AS "
            "(SELECT revenue FROM sales), "
            "second_cte AS "
            "(SELECT revenue FROM first_cte) "
            "SELECT revenue FROM second_cte;"
        ),
        (
            "SELECT source.revenue FROM "
            "(SELECT revenue FROM sales) AS source;"
        ),
        (
            "SELECT * FROM sales WHERE revenue > "
            "(SELECT AVG(revenue) FROM forecasts);"
        ),
        (
            "SELECT s.region FROM sales s "
            "WHERE EXISTS "
            "(SELECT 1 FROM sales other "
            "WHERE other.region = s.region);"
        ),
        (
            "WITH sales AS (SELECT 1 AS value) "
            "SELECT value FROM sales;"
        ),
        (
            "WITH employees AS "
            "(SELECT revenue FROM sales) "
            "SELECT revenue FROM employees;"
        ),
    ],
)
def test_allow_authorized_nested_sources(
    parser,
    validator,
    schema,
    sql,
):

    validator.validate(
        parser.parse(sql),
        schema,
    )


@pytest.mark.parametrize(
    "sql",
    [
        (
            "WITH totals AS "
            "(SELECT salary FROM employees) "
            "SELECT salary FROM totals;"
        ),
        (
            "SELECT * FROM "
            "(SELECT * FROM employees) AS source;"
        ),
        (
            "SELECT * FROM sales WHERE EXISTS "
            "(SELECT 1 FROM employees);"
        ),
        (
            "SELECT revenue FROM sales WHERE revenue > "
            "(SELECT AVG(salary) FROM employees);"
        ),
        (
            "WITH sales AS "
            "(SELECT * FROM employees) "
            "SELECT * FROM sales;"
        ),
        (
            "WITH unused AS "
            "(SELECT * FROM employees) "
            "SELECT * FROM sales;"
        ),
        (
            "WITH first_cte AS "
            "(SELECT * FROM sales), "
            "second_cte AS "
            "(SELECT * FROM employees) "
            "SELECT * FROM first_cte;"
        ),
    ],
)
def test_reject_unauthorized_nested_sources(
    parser,
    validator,
    schema,
    sql,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse(sql),
            schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_TABLE
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM read_csv_auto('sample.csv');",
        "SELECT * FROM read_csv('sample.csv');",
        "SELECT * FROM read_parquet('sample.parquet');",
        "SELECT * FROM read_json_auto('sample.json');",
        "SELECT * FROM glob('*.csv');",
    ],
)
def test_reject_external_table_sources(
    parser,
    validator,
    schema,
    sql,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse(sql),
            schema,
        )

    assert caught.value.code in {
        SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS,
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
    }


@pytest.mark.parametrize(
    "statement",
    [
        None,
        "SELECT * FROM sales;",
        123,
        True,
        exp.Delete(),
        exp.Update(),
        exp.Drop(),
        exp.Union(),
    ],
)
def test_reject_invalid_expression(
    validator,
    schema,
    statement,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            statement,
            schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


@pytest.mark.parametrize(
    "invalid_schema",
    [
        None,
        {},
        [],
        "sales",
        DatabaseSchema(),
    ],
)
def test_reject_invalid_schema(
    parser,
    validator,
    invalid_schema,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse("SELECT * FROM sales;"),
            invalid_schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SCHEMA
    )


def test_reject_insecure_schema(
    parser,
    validator,
):

    insecure_schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="invalid table",
                columns=(
                    ColumnSchema(
                        column_name="revenue",
                        data_type="BIGINT",
                    ),
                ),
            ),
        ),
    )

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse("SELECT 1;"),
            insecure_schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SCHEMA
    )


def test_schema_isolation(
    parser,
    validator,
    schema,
):

    employee_schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="employees",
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
        "SELECT salary FROM employees;"
    )

    validator.validate(
        statement,
        employee_schema,
    )

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            statement,
            schema,
        )

    assert caught.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_TABLE
    )


def test_reject_missing_scopes(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT * FROM sales;"
    )

    with patch(
        "backend.app.services.sql_table_validator.traverse_scope",
        return_value=[],
    ):

        with pytest.raises(
            SQLTableValidationError
        ) as caught:

            validator.validate(
                statement,
                schema,
            )

    assert caught.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_unexpected_scope_error_is_sanitized(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT * FROM sales;"
    )

    with patch(
        "backend.app.services.sql_table_validator.traverse_scope",
        side_effect=RuntimeError(
            "sensitive internal diagnostic"
        ),
    ):

        with pytest.raises(
            SQLTableValidationError
        ) as caught:

            validator.validate(
                statement,
                schema,
            )

    assert caught.value.code == (
        SQLValidationErrorCode.VALIDATION_FAILED
    )

    assert "sensitive" not in str(caught.value)


def test_validator_does_not_mutate_ast(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT s.revenue FROM sales AS s;"
    )

    original = statement.copy()

    validator.validate(
        statement,
        schema,
    )

    assert statement == original


def test_validator_recovers_after_rejection(
    parser,
    validator,
    schema,
):

    with pytest.raises(
        SQLTableValidationError
    ):

        validator.validate(
            parser.parse(
                "SELECT * FROM employees;"
            ),
            schema,
        )

    validator.validate(
        parser.parse(
            "SELECT * FROM sales;"
        ),
        schema,
    )


def test_error_does_not_expose_table_name(
    parser,
    validator,
    schema,
):

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator.validate(
            parser.parse(
                "SELECT * FROM confidential_records;"
            ),
            schema,
        )

    assert "confidential_records" not in str(
        caught.value
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT nonexistent_column FROM sales;",
        "SELECT password FROM sales;",
        "SELECT revenue FROM sales JOIN forecasts ON TRUE;",
        "SELECT s.* FROM sales AS s;",
    ],
)
def test_table_validation_is_not_column_authorization(
    parser,
    validator,
    schema,
    sql,
):

    validator.validate(
        parser.parse(sql),
        schema,
    )
