
import pytest

from sqlglot import exp

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationViolation,
)

from backend.app.services.sql_parser import (
    SQLParserService,
    SQLParsingError,
)

from backend.app.services.sql_operation_validator import (
    SQLOperationValidator,
    SQLOperationValidationError,
)


@pytest.fixture
def parser():
    return SQLParserService()


@pytest.fixture
def validator():
    return SQLOperationValidator()


def test_operation_error_contract():

    error = SQLOperationValidationError(
        SQLValidationErrorCode.PROHIBITED_OPERATION,
        "Operation prohibited.",
    )

    assert isinstance(
        error.violation,
        SQLValidationViolation,
    )

    assert error.code == (
        SQLValidationErrorCode.PROHIBITED_OPERATION
    )

    assert error.message == "Operation prohibited."

    assert str(error) == "Operation prohibited."

    assert error.to_dict() == {
        "code": "prohibited_operation",
        "message": "Operation prohibited.",
    }


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1;",
        "SELECT * FROM sales;",
        "SELECT revenue FROM sales;",
        "SELECT SUM(revenue) FROM sales;",
        "SELECT AVG(profit) FROM sales;",
        "SELECT MIN(revenue) FROM sales;",
        "SELECT MAX(revenue) FROM sales;",
        "SELECT COUNT(*) FROM sales;",
        "SELECT COUNT(DISTINCT order_id) FROM sales;",
        "SELECT region, SUM(revenue) FROM sales "
        "GROUP BY region;",
        "SELECT region, SUM(revenue) FROM sales "
        "GROUP BY region HAVING SUM(revenue) > 100;",
        "SELECT product FROM sales "
        "ORDER BY revenue DESC LIMIT 3;",
        "SELECT revenue - cost AS profit FROM sales;",
        "SELECT 100.0 * SUM(profit) / "
        "NULLIF(SUM(revenue), 0) FROM sales;",
        "SELECT DISTINCT region FROM sales;",
        "SELECT * FROM sales WHERE revenue > 100;",
        "SELECT * FROM sales "
        "WHERE region IN ('Lagos', 'Abuja');",
        "SELECT CAST(order_date AS DATE) FROM sales;",
        "SELECT CASE WHEN profit > 0 THEN 'profit' "
        "ELSE 'loss' END FROM sales;",
        "SELECT * FROM sales LIMIT 10 OFFSET 5;",
        "SELECT \"region\" FROM \"sales\";",
        "select sum(revenue) from sales;",
        "-- Business report\nSELECT 1;",
        "SELECT /* aggregation */ SUM(revenue) FROM sales;",
    ],
)
def test_allow_analytical_selects(
    parser,
    validator,
    sql,
):

    statement = parser.parse(sql)

    assert validator.validate(statement) is None


@pytest.mark.parametrize(
    "sql",
    [
        "WITH totals AS "
        "(SELECT SUM(revenue) AS total FROM sales) "
        "SELECT total FROM totals;",
        "WITH regional AS "
        "(SELECT region, SUM(revenue) AS total "
        "FROM sales GROUP BY region) "
        "SELECT * FROM regional;",
        "WITH first_cte AS (SELECT revenue FROM sales), "
        "second_cte AS "
        "(SELECT SUM(revenue) AS total FROM first_cte) "
        "SELECT total FROM second_cte;",
        "SELECT revenue FROM "
        "(SELECT revenue FROM sales) AS source;",
        "SELECT * FROM sales "
        "WHERE revenue > (SELECT AVG(revenue) FROM sales);",
        "SELECT * FROM sales WHERE EXISTS "
        "(SELECT 1 FROM sales AS other);",
    ],
)
def test_allow_ctes_and_subqueries(
    parser,
    validator,
    sql,
):

    statement = parser.parse(sql)

    assert validator.validate(statement) is None


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM sales;",
        "UPDATE sales SET revenue = 0;",
        "INSERT INTO sales VALUES (1);",
        "DROP TABLE sales;",
        "CREATE TABLE example (id INTEGER);",
        "CREATE TABLE example AS SELECT * FROM sales;",
        "CREATE VIEW example AS SELECT * FROM sales;",
        "ALTER TABLE sales ADD COLUMN extra INTEGER;",
        "TRUNCATE TABLE sales;",
        "COPY sales TO 'example.csv';",
        "ATTACH 'example.duckdb' AS other;",
        "DETACH other;",
        "SET threads = 4;",
        "PRAGMA version;",
        "BEGIN TRANSACTION;",
        "COMMIT;",
        "ROLLBACK;",
    ],
)
def test_reject_prohibited_statements(
    parser,
    validator,
    sql,
):

    statement = parser.parse(sql)

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.PROHIBITED_OPERATION
    )


@pytest.mark.parametrize(
    "statement",
    [
        None,
        "SELECT 1;",
        123,
        True,
        [],
        {},
    ],
)
def test_reject_invalid_ast_input(
    validator,
    statement,
):

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.INVALID_SQL
    )


@pytest.mark.parametrize(
    "statement",
    [
        exp.Literal.number(1),
        exp.Identifier(this="sales"),
        exp.Table(this=exp.Identifier(this="sales")),
        exp.Command(this="UNKNOWN"),
    ],
)
def test_reject_non_select_root(
    validator,
    statement,
):

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.PROHIBITED_OPERATION
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1 UNION SELECT 2;",
        "SELECT 1 UNION ALL SELECT 2;",
        "SELECT 1 INTERSECT SELECT 2;",
        "SELECT 1 EXCEPT SELECT 2;",
        "SELECT * FROM "
        "(SELECT 1 UNION SELECT 2) AS combined;",
        "WITH combined AS "
        "(SELECT 1 UNION SELECT 2) "
        "SELECT * FROM combined;",
    ],
)
def test_reject_set_operations(
    parser,
    validator,
    sql,
):

    statement = parser.parse(sql)

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_reject_recursive_cte(
    parser,
    validator,
):

    statement = parser.parse(
        "WITH RECURSIVE example AS "
        "(SELECT 1 AS number) "
        "SELECT number FROM example;"
    )

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


@pytest.mark.parametrize(
    "node",
    [
        exp.Delete(),
        exp.Update(),
        exp.Insert(),
        exp.Drop(),
        exp.Create(),
        exp.Alter(),
        exp.Command(this="UNKNOWN"),
        exp.Into(),
        exp.Copy(),
        exp.Lock(),
    ],
)
def test_reject_nested_prohibited_nodes(
    validator,
    node,
):

    statement = exp.Select(
        expressions=[node],
    )

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.PROHIBITED_OPERATION
    )


def test_reject_nested_set_operation(validator):

    statement = exp.Select(
        expressions=[
            exp.Union(
                this=exp.select("1"),
                expression=exp.select("2"),
            ),
        ],
    )

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


def test_reject_non_select_cte_body(validator):

    statement = exp.Select(
        expressions=[
            exp.CTE(
                this=exp.Literal.number(1),
                alias=exp.TableAlias(
                    this=exp.Identifier(this="example"),
                ),
            ),
        ],
    )

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.PROHIBITED_OPERATION
    )


def test_reject_non_select_subquery_body(validator):

    statement = exp.Select(
        expressions=[
            exp.Subquery(
                this=exp.Literal.number(1),
            ),
        ],
    )

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert caught.value.code == (
        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION
    )


@pytest.mark.parametrize(
    "keyword",
    [
        "DELETE",
        "DROP",
        "INSERT",
        "UPDATE",
        "CREATE",
        "ALTER",
        "COPY",
        "ATTACH",
        "INSTALL",
        "LOAD",
    ],
)
def test_keywords_inside_literals_are_allowed(
    parser,
    validator,
    keyword,
):

    statement = parser.parse(
        f"SELECT * FROM sales "
        f"WHERE product = '{keyword}';"
    )

    assert validator.validate(statement) is None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM sales; DELETE FROM sales;",
        "SELECT 1; SELECT 2;",
        "DELETE FROM sales; SELECT 1;",
    ],
)
def test_parser_rejects_multiple_statements(
    parser,
    sql,
):

    with pytest.raises(SQLParsingError) as caught:
        parser.parse(sql)

    assert caught.value.code == (
        SQLValidationErrorCode.MULTIPLE_STATEMENTS
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT salary FROM employees;",
        "SELECT nonexistent_column FROM sales;",
        "SELECT * FROM read_csv_auto('example.csv');",
        "SELECT * FROM information_schema.tables;",
    ],
)
def test_operation_validation_is_not_full_authorization(
    parser,
    validator,
    sql,
):

    statement = parser.parse(sql)

    assert validator.validate(statement) is None


def test_validation_does_not_mutate_ast(
    parser,
    validator,
):

    statement = parser.parse(
        "SELECT region, SUM(revenue) "
        "FROM sales GROUP BY region;"
    )

    original = statement.copy()

    validator.validate(statement)

    assert statement == original


def test_validator_recovers_after_rejection(
    parser,
    validator,
):

    prohibited = parser.parse(
        "DELETE FROM sales;"
    )

    with pytest.raises(SQLOperationValidationError):
        validator.validate(prohibited)

    permitted = parser.parse(
        "SELECT SUM(revenue) FROM sales;"
    )

    assert validator.validate(permitted) is None


def test_error_does_not_expose_sql(
    parser,
    validator,
):

    statement = parser.parse(
        "DELETE FROM sensitive_customer_records;"
    )

    with pytest.raises(
        SQLOperationValidationError
    ) as caught:

        validator.validate(statement)

    assert "sensitive_customer_records" not in (
        str(caught.value)
    )

