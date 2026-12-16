
from unittest.mock import patch

import pytest

from sqlglot import exp
from sqlglot.errors import (
    ErrorLevel,
    ParseError,
    TokenError,
)

from backend.app.schemas.sql_generation import (
    MAX_SQL_CHARACTERS,
)

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationViolation,
)

from backend.app.services.sql_parser import (
    SQLParserService,
    SQLParsingError,
)


@pytest.fixture
def parser():
    return SQLParserService()


def test_parsing_error_contract():

    error = SQLParsingError(
        SQLValidationErrorCode.PARSE_ERROR,
        "Unable to parse SQL.",
    )

    assert isinstance(
        error.violation,
        SQLValidationViolation,
    )

    assert error.code == (
        SQLValidationErrorCode.PARSE_ERROR
    )

    assert error.message == "Unable to parse SQL."

    assert str(error) == "Unable to parse SQL."

    assert error.to_dict() == {
        "code": "parse_error",
        "message": "Unable to parse SQL.",
    }


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1;",
        "SELECT revenue FROM sales;",
        "SELECT SUM(revenue) FROM sales;",
        "SELECT AVG(profit) FROM sales;",
        "SELECT COUNT(*) FROM sales;",
        "SELECT COUNT(DISTINCT order_id) FROM sales;",
        "SELECT region, SUM(revenue) FROM sales "
        "GROUP BY region;",
        "SELECT product FROM sales "
        "ORDER BY revenue DESC LIMIT 3;",
        "SELECT revenue - cost AS calculated_profit "
        "FROM sales;",
        "SELECT * FROM sales WHERE revenue > 100;",
        "SELECT * FROM sales WHERE revenue BETWEEN 100 AND 500;",
        "SELECT * FROM sales WHERE region IN ('Lagos', 'Abuja');",
        "SELECT CAST(order_date AS DATE) FROM sales;",
        "SELECT CASE WHEN profit > 0 THEN 'profit' "
        "ELSE 'loss' END FROM sales;",
        "SELECT \"region\", \"revenue\" FROM \"sales\";",
        "WITH totals AS "
        "(SELECT SUM(revenue) AS total FROM sales) "
        "SELECT total FROM totals;",
        "SELECT revenue FROM "
        "(SELECT revenue FROM sales) AS source;",
    ],
)
def test_parse_analytical_queries(parser, sql):

    statement = parser.parse(sql)

    assert isinstance(statement, exp.Select)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "SELECT 1;",
        "  SELECT 1;  ",
        "\nSELECT 1;\n",
        "\tSELECT 1;\t",
        "\r\nSELECT 1;\r\n",
        "select 1;",
        "SeLeCt 1;",
    ],
)
def test_parse_sql_formatting(parser, sql):

    statement = parser.parse(sql)

    assert isinstance(statement, exp.Select)


@pytest.mark.parametrize(
    "sql",
    [
        None,
        123,
        1.5,
        True,
        [],
        {},
        b"SELECT 1;",
    ],
)
def test_reject_non_string_input(parser, sql):

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


@pytest.mark.parametrize(
    "sql",
    [
        "",
        " ",
        "\n",
        "\t",
        "\r\n",
        " \n\t ",
    ],
)
def test_reject_blank_input(parser, sql):

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


@pytest.mark.parametrize(
    "character",
    [
        "\x00",
        "\x01",
        "\x07",
        "\x08",
        "\x0b",
        "\x0c",
        "\x1b",
        "\x7f",
        "\u0085",
        "\u200b",
        "\u200d",
        "\u202e",
        "\ufeff",
        "\ud800",
    ],
)
def test_reject_unsupported_characters(
    parser,
    character,
):

    sql = f"SELECT '{character}';"

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


def test_reject_oversized_sql(parser):

    sql = "x" * (MAX_SQL_CHARACTERS + 1)

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


def test_raw_length_checked_before_stripping(parser):

    sql = "SELECT 1;" + (
        " " * MAX_SQL_CHARACTERS
    )

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


def test_accept_maximum_length(parser):

    prefix = "SELECT 1;"

    sql = prefix + (
        " " * (
            MAX_SQL_CHARACTERS - len(prefix)
        )
    )

    assert len(sql) == MAX_SQL_CHARACTERS

    statement = parser.parse(sql)

    assert isinstance(statement, exp.Select)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1; SELECT 2;",
        "SELECT * FROM sales; DELETE FROM sales;",
        "SELECT * FROM sales; DROP TABLE sales;",
        "DELETE FROM sales; SELECT 1;",
        "SELECT 1;\nSELECT 2;",
        "SELECT 1; -- comment\nSELECT 2;",
        "SELECT 1; /* comment */ SELECT 2;",
        "SELECT 1; SELECT 2; SELECT 3;",
    ],
)
def test_reject_multiple_statements(parser, sql):

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.MULTIPLE_STATEMENTS
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 'Laptop; Monitor';",
        "SELECT 'a;b;c';",
        "SELECT 'DELETE FROM sales;';",
        "SELECT 'DROP TABLE sales;';",
        "SELECT * FROM sales "
        "WHERE product = 'DELETE';",
        "SELECT 'Café';",
        "SELECT '東京';",
        "SELECT '₦';",
    ],
)
def test_parse_legitimate_string_literals(
    parser,
    sql,
):

    statement = parser.parse(sql)

    assert isinstance(statement, exp.Select)


@pytest.mark.parametrize(
    "sql",
    [
        "-- Business report\nSELECT 1;",
        "/* Business report */ SELECT 1;",
        "SELECT /* aggregation */ SUM(revenue) "
        "FROM sales;",
    ],
)
def test_parse_queries_with_comments(parser, sql):

    statement = parser.parse(sql)

    assert isinstance(statement, exp.Select)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT (",
        "SELECT SUM(",
        "SELECT 'unterminated",
        "SELECT * FROM (",
    ],
)
def test_reject_malformed_sql(parser, sql):

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.PARSE_ERROR
    )


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM sales;",
        "UPDATE sales SET revenue = 0;",
        "DROP TABLE sales;",
        "INSERT INTO sales VALUES (1);",
        "CREATE TABLE example (id INTEGER);",
    ],
)
def test_parsing_does_not_authorize_operations(
    parser,
    sql,
):

    statement = parser.parse(sql)

    assert isinstance(statement, exp.Expression)

    assert not isinstance(statement, exp.Select)


def test_external_resource_query_can_be_parsed(parser):

    statement = parser.parse(
        "SELECT * FROM read_csv_auto('sample.csv');"
    )

    assert isinstance(statement, exp.Select)


def test_parser_uses_duckdb_dialect(parser):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        return_value=[exp.Select()],
    ) as mocked_parse:

        parser.parse("  SELECT 1;  ")

    mocked_parse.assert_called_once_with(
        "SELECT 1;",
        read="duckdb",
        error_level=ErrorLevel.RAISE,
    )


@pytest.mark.parametrize(
    "error",
    [
        ParseError("Sensitive parser details"),
        TokenError("Sensitive tokenizer details"),
    ],
)
def test_parser_errors_are_sanitized(parser, error):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        side_effect=error,
    ):

        with pytest.raises(SQLParsingError) as caught:
            parser.parse("SELECT 1;")

    assert caught.value.code == (
        SQLValidationErrorCode.PARSE_ERROR
    )

    assert caught.value.message == (
        "Unable to parse the SQL candidate."
    )

    assert "Sensitive" not in str(caught.value)


def test_recursion_error_is_controlled(parser):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        side_effect=RecursionError(
            "Internal recursion details"
        ),
    ):

        with pytest.raises(SQLParsingError) as caught:
            parser.parse("SELECT 1;")

    assert caught.value.code == (
        SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED
    )


def test_unexpected_parser_failure_is_controlled(
    parser,
):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        side_effect=RuntimeError(
            "Internal implementation details"
        ),
    ):

        with pytest.raises(SQLParsingError) as caught:
            parser.parse("SELECT 1;")

    assert caught.value.code == (
        SQLValidationErrorCode.VALIDATION_FAILED
    )

    assert "Internal" not in str(caught.value)


@pytest.mark.parametrize(
    "parser_result",
    [
        [],
        [None],
    ],
)
def test_reject_missing_expression(
    parser,
    parser_result,
):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        return_value=parser_result,
    ):

        with pytest.raises(SQLParsingError) as caught:
            parser.parse("SELECT 1;")

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


def test_reject_unexpected_expression_type(parser):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        return_value=["unexpected"],
    ):

        with pytest.raises(SQLParsingError) as caught:
            parser.parse("SELECT 1;")

    assert caught.value.code == (
        SQLValidationErrorCode.VALIDATION_FAILED
    )


def test_reject_additional_empty_statement(parser):

    with patch(
        "backend.app.services.sql_parser.sqlglot.parse",
        return_value=[
            exp.Select(),
            None,
        ],
    ):

        with pytest.raises(SQLParsingError) as caught:
            parser.parse("SELECT 1;;")

    assert caught.value.code == (
        SQLValidationErrorCode.MULTIPLE_STATEMENTS
    )


def test_parser_recovers_after_invalid_input(parser):

    with pytest.raises(SQLParsingError):
        parser.parse("SELECT (")

    statement = parser.parse(
        "SELECT SUM(revenue) FROM sales;"
    )

    assert isinstance(statement, exp.Select)


def test_parser_returns_independent_expressions(parser):

    first = parser.parse("SELECT 1;")
    second = parser.parse("SELECT 1;")

    assert first == second

    assert first is not second

