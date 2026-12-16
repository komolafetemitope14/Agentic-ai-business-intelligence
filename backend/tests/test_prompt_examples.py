import duckdb
import pytest

from pydantic import ValidationError

from backend.app.prompts.examples import (
    TEXT_TO_SQL_EXAMPLES,
)

from backend.app.schemas.prompt import (
    FewShotExample,
    MAX_QUESTION_CHARACTERS,
    MAX_EXAMPLE_SQL_CHARACTERS,
)


@pytest.fixture
def database():

    connection = duckdb.connect(":memory:")

    connection.execute("""
        CREATE TABLE example_sales (
            product VARCHAR,
            region VARCHAR,
            revenue BIGINT,
            profit BIGINT,
            order_date DATE
        )
    """)

    connection.execute("""
        INSERT INTO example_sales VALUES
        ('Laptop', 'Lagos', 1000, 300, '2026-01-01'),
        ('Phone', 'Abuja', 500, 100, '2026-01-15'),
        ('Laptop', 'Lagos', 1500, 450, '2026-02-01'),
        ('Tablet', 'Kano', 1000, 150, '2026-02-15')
    """)

    connection.execute("""
        CREATE TABLE example_employees (
            salary BIGINT
        )
    """)

    connection.execute("""
        INSERT INTO example_employees VALUES
        (40000),
        (60000),
        (80000)
    """)

    connection.execute("""
        CREATE TABLE example_orders (
            customer_id BIGINT
        )
    """)

    connection.execute("""
        INSERT INTO example_orders VALUES
        (1),
        (1),
        (2),
        (3)
    """)

    connection.execute("""
        CREATE TABLE example_shipments (
            delivery_days BIGINT
        )
    """)

    connection.execute("""
        INSERT INTO example_shipments VALUES
        (2),
        (5),
        (6),
        (8)
    """)

    try:
        yield connection

    finally:
        connection.close()


def test_example_collection_is_tuple():

    assert isinstance(TEXT_TO_SQL_EXAMPLES, tuple)


def test_expected_example_count():

    assert len(TEXT_TO_SQL_EXAMPLES) == 8


def test_examples_have_unique_questions():

    questions = [
        example.question.question
        for example in TEXT_TO_SQL_EXAMPLES
    ]

    assert len(questions) == len(set(questions))


def test_examples_have_unique_sql():

    statements = [
        example.sql
        for example in TEXT_TO_SQL_EXAMPLES
    ]

    assert len(statements) == len(set(statements))


@pytest.mark.parametrize(
    "example",
    TEXT_TO_SQL_EXAMPLES
)
def test_examples_are_valid_models(example):

    assert isinstance(example, FewShotExample)


@pytest.mark.parametrize(
    "example",
    TEXT_TO_SQL_EXAMPLES
)
def test_examples_respect_question_limit(example):

    assert (
        0 < len(example.question.question)
        <= MAX_QUESTION_CHARACTERS
    )


@pytest.mark.parametrize(
    "example",
    TEXT_TO_SQL_EXAMPLES
)
def test_examples_respect_sql_limit(example):

    assert (
        0 < len(example.sql)
        <= MAX_EXAMPLE_SQL_CHARACTERS
    )


@pytest.mark.parametrize(
    "example",
    TEXT_TO_SQL_EXAMPLES
)
def test_examples_use_fictional_tables(example):

    assert "FROM example_" in example.sql


@pytest.mark.parametrize(
    "example",
    TEXT_TO_SQL_EXAMPLES
)
def test_examples_have_single_select_shape(example):

    assert example.sql.startswith("SELECT ")

    assert example.sql.endswith(";")

    assert example.sql.count(";") == 1


@pytest.mark.parametrize(
    "example",
    TEXT_TO_SQL_EXAMPLES
)
def test_example_serialization_round_trip(example):

    restored = FewShotExample.model_validate_json(
        example.model_dump_json()
    )

    assert restored == example


def test_examples_are_immutable():

    with pytest.raises(ValidationError):

        TEXT_TO_SQL_EXAMPLES[0].sql = "SELECT 1;"


def test_total_revenue_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[0].sql
    ).fetchall()

    assert result == [(4000,)]


def test_average_salary_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[1].sql
    ).fetchall()

    assert result == [(60000.0,)]


def test_unique_customers_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[2].sql
    ).fetchall()

    assert result == [(3,)]


def test_revenue_by_region_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[3].sql
    ).fetchall()

    assert result == [
        ("Lagos", 2500),
        ("Kano", 1000),
        ("Abuja", 500),
    ]


def test_top_products_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[4].sql
    ).fetchall()

    assert result == [
        ("Laptop", 2500),
        ("Tablet", 1000),
        ("Phone", 500),
    ]


def test_profit_margin_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[5].sql
    ).fetchone()

    assert result[0] == pytest.approx(25.0)


def test_profit_margin_handles_zero_revenue(database):

    database.execute(
        "UPDATE example_sales SET revenue = 0"
    )

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[5].sql
    ).fetchone()

    assert result[0] is None


def test_monthly_revenue_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[6].sql
    ).fetchall()

    actual = [
        (month.isoformat()[:10], revenue)
        for month, revenue in result
    ]

    assert actual == [
        ("2026-01-01", 1500),
        ("2026-02-01", 2500),
    ]


def test_delayed_shipments_example(database):

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[7].sql
    ).fetchall()

    assert result == [(2,)]


def test_empty_dataset_revenue_example(database):

    database.execute(
        "DELETE FROM example_sales"
    )

    result = database.execute(
        TEXT_TO_SQL_EXAMPLES[0].sql
    ).fetchone()

    assert result[0] is None
