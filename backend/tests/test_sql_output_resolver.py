from unittest.mock import patch

import pytest
from sqlglot import exp

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
)
from backend.app.services.sql_output_resolver import (
    SQLOutputResolutionError,
    SQLOutputResolver,
)
from backend.app.services.sql_parser import SQLParserService


@pytest.fixture
def parser():
    return SQLParserService()


@pytest.fixture
def resolver():
    return SQLOutputResolver()


@pytest.mark.parametrize(
    "sql, expected",
    [
        (
            "SELECT revenue FROM sales",
            ("revenue",),
        ),
        (
            "SELECT sales.revenue FROM sales",
            ("revenue",),
        ),
        (
            "SELECT region, revenue FROM sales",
            ("region", "revenue"),
        ),
        (
            "SELECT revenue AS amount FROM sales",
            ("amount",),
        ),
        (
            "SELECT SUM(revenue) AS total FROM sales",
            ("total",),
        ),
        (
            "SELECT COUNT(*) AS orders FROM sales",
            ("orders",),
        ),
        (
            "SELECT revenue - profit AS difference FROM sales",
            ("difference",),
        ),
        (
            "SELECT 100 AS target",
            ("target",),
        ),
        (
            "SELECT 'Lagos' AS region",
            ("region",),
        ),
        (
            "SELECT NULL AS missing_value",
            ("missing_value",),
        ),
        (
            "SELECT TRUE AS active",
            ("active",),
        ),
        (
            "SELECT REVENUE FROM sales",
            ("revenue",),
        ),
        (
            "SELECT revenue AS AMOUNT FROM sales",
            ("amount",),
        ),
        (
            'SELECT revenue AS "Total Revenue" FROM sales',
            ("total revenue",),
        ),
        (
            "SELECT SUM(revenue) AS _col_0 FROM sales",
            ("_col_0",),
        ),
        (
            "SELECT _col_0 FROM sales",
            ("_col_0",),
        ),
        (
            "SELECT region, SUM(revenue) AS total "
            "FROM sales GROUP BY region",
            ("region", "total"),
        ),
        (
            "SELECT revenue AS actual, "
            "profit AS earnings FROM sales",
            ("actual", "earnings"),
        ),
        (
            "SELECT CASE WHEN revenue > 100 "
            "THEN 'high' ELSE 'low' END AS category "
            "FROM sales",
            ("category",),
        ),
        (
            "SELECT ROW_NUMBER() OVER "
            "(ORDER BY revenue) AS rn FROM sales",
            ("rn",),
        ),
        (
            "SELECT CAST(revenue AS DOUBLE) AS amount "
            "FROM sales",
            ("amount",),
        ),
        (
            "SELECT COALESCE(revenue, 0) AS amount "
            "FROM sales",
            ("amount",),
        ),
        (
            "SELECT COUNT(DISTINCT order_id) AS orders "
            "FROM sales",
            ("orders",),
        ),
        (
            'SELECT revenue AS "Éarnings" FROM sales',
            ("Éarnings",),
        ),
    ],
)
def test_resolve_supported_outputs(
    parser,
    resolver,
    sql,
    expected,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    result = resolver.resolve(statement)

    assert result == expected
    assert isinstance(result, tuple)
    assert statement == snapshot


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT SUM(revenue) FROM sales",
        "SELECT COUNT(*) FROM sales",
        "SELECT revenue - profit FROM sales",
        "SELECT 100",
        "SELECT 'Lagos'",
        "SELECT NULL",
        "SELECT TRUE",
        "SELECT * FROM sales",
        "SELECT sales.* FROM sales",
        "SELECT * EXCLUDE (profit) FROM sales",
        "SELECT COLUMNS('.*') FROM sales",
        "SELECT revenue, revenue FROM sales",
        "SELECT revenue, REVENUE FROM sales",
        "SELECT revenue AS amount, profit AS amount "
        "FROM sales",
        "SELECT revenue AS amount, profit AS AMOUNT "
        "FROM sales",
        "SELECT revenue, profit AS revenue FROM sales",
        "SELECT sales.revenue, forecasts.revenue "
        "FROM sales JOIN forecasts "
        "ON sales.region = forecasts.region",
        'SELECT revenue AS "Amount", '
        'profit AS "AMOUNT" FROM sales',
        "SELECT (SELECT MAX(revenue) FROM sales) AS total",
        "SELECT main.sales.revenue FROM sales",
        "SELECT revenue, SUM(profit) FROM sales",
        "SELECT CAST(revenue AS DOUBLE) FROM sales",
    ],
)
def test_reject_unsupported_outputs(
    parser,
    resolver,
    sql,
):
    statement = parser.parse(sql)
    snapshot = statement.copy()

    with pytest.raises(SQLOutputResolutionError) as error:
        resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )

    assert statement == snapshot


@pytest.mark.parametrize(
    "statement",
    [
        None,
        "SELECT revenue FROM sales",
        100,
        exp.Literal.number(1),
        exp.Table(this=exp.Identifier(this="sales")),
    ],
)
def test_reject_non_select_input(
    resolver,
    statement,
):
    with pytest.raises(SQLOutputResolutionError) as error:
        resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_reject_empty_select(resolver):
    statement = exp.Select()

    with pytest.raises(SQLOutputResolutionError) as error:
        resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_reject_empty_output_identifier(resolver):
    statement = exp.Select(
        expressions=[
            exp.Alias(
                this=exp.Literal.number(1),
                alias=exp.Identifier(this=""),
            )
        ]
    )

    with pytest.raises(SQLOutputResolutionError) as error:
        resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_reject_invalid_alias_structure(resolver):
    statement = exp.Select(
        expressions=[
            exp.Alias(
                this=exp.Literal.number(1),
                alias=exp.Literal.number(2),
            )
        ]
    )

    with pytest.raises(SQLOutputResolutionError) as error:
        resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_reject_anonymous_dynamic_columns(resolver):
    statement = exp.Select(
        expressions=[
            exp.Alias(
                this=exp.Anonymous(
                    this="COLUMNS",
                    expressions=[
                        exp.Literal.string(".*")
                    ],
                ),
                alias=exp.Identifier(this="amount"),
            )
        ]
    )

    with pytest.raises(SQLOutputResolutionError) as error:
        resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_error_contract():
    error = SQLOutputResolutionError(
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
        "Unsupported intermediate output.",
    )

    assert str(error) == "Unsupported intermediate output."

    assert error.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )

    assert error.message == (
        "Unsupported intermediate output."
    )

    assert error.to_dict() == {
        "code": "unsupported_expression",
        "message": "Unsupported intermediate output.",
    }


def test_resolve_original_cte_outputs(
    parser,
    resolver,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT region, SUM(revenue) AS amount "
        "FROM sales GROUP BY region"
        ") SELECT amount FROM totals"
    )

    cte = next(statement.find_all(exp.CTE))

    assert resolver.resolve(cte.this) == (
        "region",
        "amount",
    )


def test_resolve_original_derived_outputs(
    parser,
    resolver,
):
    statement = parser.parse(
        "SELECT source.amount FROM ("
        "SELECT revenue AS amount FROM sales"
        ") AS source"
    )

    derived = next(statement.find_all(exp.Subquery))

    assert resolver.resolve(derived.this) == (
        "amount",
    )


def test_reject_generated_intermediate_name(
    parser,
    resolver,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT SUM(revenue) FROM sales"
        ") SELECT _col_0 FROM totals"
    )

    cte = next(statement.find_all(exp.CTE))

    with pytest.raises(SQLOutputResolutionError):
        resolver.resolve(cte.this)


def test_allow_explicit_generated_style_name(
    parser,
    resolver,
):
    statement = parser.parse(
        "WITH totals AS ("
        "SELECT SUM(revenue) AS _col_0 FROM sales"
        ") SELECT _col_0 FROM totals"
    )

    cte = next(statement.find_all(exp.CTE))

    assert resolver.resolve(cte.this) == (
        "_col_0",
    )


def test_output_resolution_is_not_column_authorization(
    parser,
    resolver,
):
    statement = parser.parse(
        "SELECT salary AS amount FROM sales"
    )

    assert resolver.resolve(statement) == (
        "amount",
    )


def test_recursion_error_is_normalized(
    parser,
    resolver,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch.object(
        resolver,
        "_resolve_projection_name",
        side_effect=RecursionError,
    ):
        with pytest.raises(SQLOutputResolutionError) as error:
            resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED
    )


def test_unexpected_error_is_normalized(
    parser,
    resolver,
):
    statement = parser.parse(
        "SELECT revenue FROM sales"
    )

    with patch.object(
        resolver,
        "_resolve_projection_name",
        side_effect=RuntimeError("Internal diagnostic"),
    ):
        with pytest.raises(SQLOutputResolutionError) as error:
            resolver.resolve(statement)

    assert (
        error.value.code
        == SQLValidationErrorCode.VALIDATION_FAILED
    )

    assert "Internal diagnostic" not in str(error.value)


def test_recovery_after_resolution_failure(
    parser,
    resolver,
):
    invalid = parser.parse(
        "SELECT SUM(revenue) FROM sales"
    )

    valid = parser.parse(
        "SELECT SUM(revenue) AS total FROM sales"
    )

    with pytest.raises(SQLOutputResolutionError):
        resolver.resolve(invalid)

    assert resolver.resolve(valid) == (
        "total",
    )
