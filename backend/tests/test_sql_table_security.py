from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlglot import exp
from sqlglot.optimizer.scope import Scope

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
        ),
    )


@pytest.mark.parametrize(
    "sql",
    [
        (
            "WITH totals AS "
            "(SELECT revenue FROM sales) "
            "SELECT * FROM TOTALS;"
        ),
        (
            "WITH totals AS "
            "(SELECT revenue FROM sales) "
            'SELECT * FROM "TOTALS";'
        ),
        (
            "WITH TOTALS AS "
            "(SELECT revenue FROM sales) "
            "SELECT * FROM totals;"
        ),
        (
            'WITH "TOTALS" AS '
            "(SELECT revenue FROM sales) "
            'SELECT * FROM "totals";'
        ),
        (
            "WITH totals(AMOUNT) AS "
            "(SELECT revenue FROM sales) "
            "SELECT amount FROM TOTALS;"
        ),
        (
            "WITH FIRST_CTE AS "
            "(SELECT revenue FROM sales), "
            "second_cte AS "
            "(SELECT revenue FROM first_cte) "
            "SELECT * FROM SECOND_CTE;"
        ),
        (
            "WITH SALES AS "
            "(SELECT 1 AS revenue) "
            "SELECT revenue FROM sales;"
        ),
        (
            "SELECT S.revenue "
            "FROM SALES AS s;"
        ),
        (
            "SELECT SOURCE.revenue FROM "
            "(SELECT revenue FROM SALES) "
            "AS source;"
        ),
        (
            "WITH ToTaLs AS "
            "(SELECT SUM(REVENUE) AS amount "
            "FROM SALES) "
            "SELECT AMOUNT FROM tOtAlS;"
        ),
    ],
)
def test_allow_case_insensitive_sources(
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
            "SELECT a.revenue FROM sales a "
            "JOIN sales A ON TRUE;"
        ),
        (
            'SELECT a.revenue FROM sales "a" '
            'JOIN sales "A" ON TRUE;'
        ),
        (
            "SELECT source.revenue FROM sales source "
            "JOIN sales SOURCE ON TRUE;"
        ),
    ],
)
def test_reject_case_insensitive_duplicate_aliases(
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
        SQLValidationErrorCode.VALIDATION_FAILED
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM EMPLOYEES;",
        "SELECT * FROM MAIN.SALES;",
        (
            "WITH SALES AS "
            "(SELECT salary FROM employees) "
            "SELECT * FROM sales;"
        ),
        (
            "WITH totals AS "
            "(SELECT revenue FROM sales) "
            "SELECT * FROM MAIN.TOTALS;"
        ),
        (
            "WITH SALES AS "
            "(SELECT 1 AS revenue) "
            "SELECT * FROM "
            "(WITH sales AS "
            "(SELECT salary FROM employees) "
            "SELECT * FROM SALES) AS source;"
        ),
        (
            "WITH UNUSED AS "
            "(SELECT salary FROM EMPLOYEES) "
            "SELECT * FROM SALES;"
        ),
        "SELECT * FROM 'sample.csv';",
    ],
)
def test_normalization_preserves_table_restrictions(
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
        "SELECT * FROM read_csv_auto('Sample.csv');",
        "SELECT * FROM read_parquet('Sample.parquet');",
        "SELECT * FROM duckdb_tables();",
        "SELECT * FROM range(10);",
    ],
)
def test_normalization_preserves_external_restrictions(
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
        SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS
    )


@pytest.mark.parametrize(
    ("original", "expected"),
    [
        ("SALES", "sales"),
        ("ToTaLs", "totals"),
        ("Revenue", "revenue"),
        ("CAFÉ", "cafÉ"),
        ("İD", "İd"),
        ("Straße", "straße"),
        ("東京", "東京"),
        ("₦Revenue", "₦revenue"),
    ],
)
def test_ascii_only_identifier_normalization(
    validator,
    original,
    expected,
):

    assert validator._normalize_identifier(
        original
    ) == expected


def test_normalization_preserves_original_ast(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "WITH TOTALS AS "
        "(SELECT REVENUE FROM SALES) "
        "SELECT * FROM totals;"
    )

    snapshot = statement.copy()

    validator.validate(
        statement,
        schema,
    )

    assert statement == snapshot

    assert statement.sql(
        dialect="duckdb"
    ) == snapshot.sql(
        dialect="duckdb"
    )


def test_normalization_creates_independent_ast(
    parser,
    validator,
):

    original = parser.parse(
        "SELECT REVENUE FROM SALES;"
    )

    normalized = validator._normalize_statement(
        original
    )

    assert normalized is not original

    assert normalized.sql(
        dialect="duckdb"
    ) == "SELECT revenue FROM sales"

    assert original.sql(
        dialect="duckdb"
    ) == "SELECT REVENUE FROM SALES"


def test_normalization_preserves_literals(
    parser,
    validator,
):

    original = parser.parse(
        "SELECT 'TOTALS', 'Lagos', 100 "
        "FROM SALES "
        "WHERE REGION = 'ABUJA';"
    )

    normalized = validator._normalize_statement(
        original
    )

    original_literals = [
        (literal.this, literal.is_string)
        for literal in original.find_all(
            exp.Literal
        )
    ]

    normalized_literals = [
        (literal.this, literal.is_string)
        for literal in normalized.find_all(
            exp.Literal
        )
    ]

    assert normalized_literals == original_literals


def test_normalization_preserves_quoted_identifiers(
    parser,
    validator,
):

    original = parser.parse(
        'SELECT "REVENUE" FROM "SALES";'
    )

    normalized = validator._normalize_statement(
        original
    )

    identifiers = list(
        normalized.find_all(exp.Identifier)
    )

    assert identifiers

    assert all(
        identifier.args.get("quoted")
        for identifier in identifiers
    )

    assert normalized.sql(
        dialect="duckdb"
    ) == 'SELECT "revenue" FROM "sales"'


def test_rejected_statement_remains_unchanged(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT * FROM EMPLOYEES;"
    )

    snapshot = statement.copy()

    with pytest.raises(
        SQLTableValidationError
    ):

        validator.validate(
            statement,
            schema,
        )

    assert statement == snapshot


def test_defensive_non_identifier_physical_source(
    validator,
):

    table = exp.Table(
        this=exp.Anonymous(
            this="read_csv_auto",
            expressions=[
                exp.Literal.string("sample.csv")
            ],
        )
    )

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator._validate_physical_table(
            table,
            {"sales"},
        )

    assert caught.value.code == (
        SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS
    )


def test_defensive_qualified_physical_source(
    validator,
):

    table = exp.Table(
        this=exp.to_identifier("sales"),
        db=exp.to_identifier("main"),
    )

    with pytest.raises(
        SQLTableValidationError
    ) as caught:

        validator._validate_physical_table(
            table,
            {"sales"},
        )

    assert caught.value.code == (
        SQLValidationErrorCode.UNAUTHORIZED_TABLE
    )


def test_reject_unsupported_derived_source(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT 1;"
    )

    derived_scope = Scope(
        exp.Union()
    )

    fake_scope = SimpleNamespace(
        selected_sources={
            "derived": (
                exp.Subquery(),
                derived_scope,
            ),
        }
    )

    with patch(
        "backend.app.services.sql_table_validator.traverse_scope",
        return_value=[fake_scope],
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

    assert caught.value.message == (
        "Unsupported derived query source."
    )


def test_reject_unknown_source_type(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT 1;"
    )

    fake_scope = SimpleNamespace(
        selected_sources={
            "unknown": (
                exp.Identifier(this="unknown"),
                object(),
            ),
        }
    )

    with patch(
        "backend.app.services.sql_table_validator.traverse_scope",
        return_value=[fake_scope],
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

    assert caught.value.message == (
        "Unsupported SQL table source."
    )


def test_reject_unresolved_table_reference(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT * FROM sales;"
    )

    incomplete_scope = SimpleNamespace(
        selected_sources={}
    )

    with patch(
        "backend.app.services.sql_table_validator.traverse_scope",
        return_value=[incomplete_scope],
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

    assert caught.value.message == (
        "SQL contains an unresolved table reference."
    )


def test_normalization_failure_is_sanitized(
    parser,
    validator,
    schema,
):

    statement = parser.parse(
        "SELECT * FROM sales;"
    )

    with patch.object(
        validator,
        "_normalize_statement",
        side_effect=RuntimeError(
            "sensitive normalization diagnostic"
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

    assert "sensitive" not in str(
        caught.value
    )


def test_normalization_is_idempotent(
    parser,
    validator,
):

    statement = parser.parse(
        "WITH TOTALS AS "
        "(SELECT REVENUE FROM SALES) "
        "SELECT * FROM TOTALS;"
    )

    first = validator._normalize_statement(
        statement
    )

    second = validator._normalize_statement(
        first
    )

    assert first == second
