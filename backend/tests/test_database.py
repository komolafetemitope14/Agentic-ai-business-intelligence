import pandas as pd
import pytest

from backend.app.services.database import (
    DatabaseError,
    DatabaseService,
)


@pytest.fixture
def database():
    with DatabaseService() as service:
        yield service


@pytest.fixture
def sample_dataframe():
    return pd.DataFrame({
        "product": ["Laptop", "Monitor"],
        "revenue": [1200, 350]
    })


def test_create_table(database, sample_dataframe):
    database.create_table(
        "sales",
        sample_dataframe
    )

    assert "sales" in database.list_tables()


def test_execute_query(database, sample_dataframe):
    database.create_table(
        "sales",
        sample_dataframe
    )

    result = database.execute_query("""
        SELECT SUM(revenue) AS total_revenue
        FROM sales
    """)

    assert result.iloc[0]["total_revenue"] == 1550


def test_get_table_schema(database, sample_dataframe):
    database.create_table(
        "sales",
        sample_dataframe
    )

    schema = database.get_table_schema("sales")

    column_names = [
        column["column_name"]
        for column in schema
    ]

    assert column_names == ["product", "revenue"]

    assert all(
        "data_type" in column
        for column in schema
    )


def test_invalid_table_name(database, sample_dataframe):
    with pytest.raises(
        DatabaseError,
        match="Invalid table name"
    ):
        database.create_table(
            "invalid table",
            sample_dataframe
        )


def test_invalid_sql_query(database):
    with pytest.raises(
        DatabaseError,
        match="Unable to execute SQL query"
    ):
        database.execute_query(
            "SELECT * FROM nonexistent_table"
        )


def test_replace_existing_table(
    database,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    replacement = pd.DataFrame({
        "product": ["Tablet"],
        "revenue": [600]
    })

    database.create_table(
        "sales",
        replacement
    )

    result = database.execute_query(
        "SELECT * FROM sales"
    )

    assert len(result) == 1
    assert result.iloc[0]["product"] == "Tablet"
    assert result.iloc[0]["revenue"] == 600
