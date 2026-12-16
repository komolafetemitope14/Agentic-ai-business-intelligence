import json

import pytest

from pydantic import ValidationError

from backend.app.schemas.database import (
    ColumnSchema,
    TableSchema,
    DatabaseSchema,
)


@pytest.fixture
def sample_column():
    return ColumnSchema(
        column_name="revenue",
        data_type="BIGINT"
    )


@pytest.fixture
def sample_table(sample_column):
    return TableSchema(
        table_name="sales",
        columns=(sample_column,)
    )


@pytest.fixture
def sample_schema(sample_table):
    return DatabaseSchema(
        tables=(sample_table,)
    )


def test_valid_column(sample_column):
    assert sample_column.column_name == "revenue"
    assert sample_column.data_type == "BIGINT"


@pytest.mark.parametrize(
    "name",
    ["", " ", "   ", "\t", "\n"]
)
def test_invalid_column_name(name):
    with pytest.raises(ValidationError):
        ColumnSchema(
            column_name=name,
            data_type="BIGINT"
        )


@pytest.mark.parametrize(
    "data_type",
    ["", " ", "   ", "\t", "\n"]
)
def test_invalid_data_type(data_type):
    with pytest.raises(ValidationError):
        ColumnSchema(
            column_name="revenue",
            data_type=data_type
        )


def test_column_name_requires_string():
    with pytest.raises(ValidationError):
        ColumnSchema(
            column_name=123,
            data_type="BIGINT"
        )


def test_data_type_requires_string():
    with pytest.raises(ValidationError):
        ColumnSchema(
            column_name="revenue",
            data_type=123
        )


def test_column_rejects_extra_fields():
    with pytest.raises(ValidationError):
        ColumnSchema(
            column_name="revenue",
            data_type="BIGINT",
            unexpected="value"
        )


def test_column_is_immutable(sample_column):
    with pytest.raises(ValidationError):
        sample_column.column_name = "profit"


def test_preserve_original_column_name():
    column = ColumnSchema(
        column_name="Total Revenue",
        data_type="BIGINT"
    )

    assert column.column_name == "Total Revenue"


def test_valid_table(sample_table):
    assert sample_table.table_name == "sales"
    assert len(sample_table.columns) == 1


@pytest.mark.parametrize(
    "name",
    ["", " ", "   ", "\t", "\n"]
)
def test_invalid_table_name(name, sample_column):
    with pytest.raises(ValidationError):
        TableSchema(
            table_name=name,
            columns=(sample_column,)
        )


def test_table_requires_columns():
    with pytest.raises(ValidationError):
        TableSchema(
            table_name="sales",
            columns=()
        )


def test_duplicate_columns(sample_column):
    with pytest.raises(
        ValidationError,
        match="Column names must be unique"
    ):
        TableSchema(
            table_name="sales",
            columns=(
                sample_column,
                sample_column
            )
        )


def test_case_insensitive_duplicate_columns(
    sample_column
):
    duplicate = ColumnSchema(
        column_name="REVENUE",
        data_type="BIGINT"
    )

    with pytest.raises(
        ValidationError,
        match="Column names must be unique"
    ):
        TableSchema(
            table_name="sales",
            columns=(
                sample_column,
                duplicate
            )
        )


def test_table_rejects_extra_fields(sample_column):
    with pytest.raises(ValidationError):
        TableSchema(
            table_name="sales",
            columns=(sample_column,),
            unexpected=True
        )


def test_table_is_immutable(sample_table):
    with pytest.raises(ValidationError):
        sample_table.table_name = "customers"


def test_columns_require_tuple(sample_column):
    with pytest.raises(ValidationError):
        TableSchema(
            table_name="sales",
            columns=[sample_column]
        )


def test_valid_database_schema(sample_schema):
    assert sample_schema.dialect == "duckdb"
    assert len(sample_schema.tables) == 1
    assert sample_schema.tables[0].table_name == "sales"


def test_empty_database_schema():
    schema = DatabaseSchema()

    assert schema.dialect == "duckdb"
    assert schema.tables == ()


def test_multiple_tables(sample_table, sample_column):
    customers = TableSchema(
        table_name="customers",
        columns=(sample_column,)
    )

    schema = DatabaseSchema(
        tables=(sample_table, customers)
    )

    assert len(schema.tables) == 2


def test_duplicate_tables(sample_table):
    with pytest.raises(
        ValidationError,
        match="Table names must be unique"
    ):
        DatabaseSchema(
            tables=(
                sample_table,
                sample_table
            )
        )


def test_case_insensitive_duplicate_tables(
    sample_table,
    sample_column
):
    duplicate = TableSchema(
        table_name="SALES",
        columns=(sample_column,)
    )

    with pytest.raises(
        ValidationError,
        match="Table names must be unique"
    ):
        DatabaseSchema(
            tables=(
                sample_table,
                duplicate
            )
        )


def test_unsupported_database_dialect():
    with pytest.raises(ValidationError):
        DatabaseSchema(
            dialect="postgresql"
        )


def test_database_rejects_extra_fields():
    with pytest.raises(ValidationError):
        DatabaseSchema(
            unexpected=True
        )


def test_database_is_immutable(sample_schema):
    with pytest.raises(ValidationError):
        sample_schema.tables = ()


def test_tables_require_tuple(sample_table):
    with pytest.raises(ValidationError):
        DatabaseSchema(
            tables=[sample_table]
        )


def test_dictionary_serialization(sample_schema):
    result = sample_schema.model_dump()

    assert result == {
        "dialect": "duckdb",
        "tables": (
            {
                "table_name": "sales",
                "columns": (
                    {
                        "column_name": "revenue",
                        "data_type": "BIGINT"
                    },
                )
            },
        )
    }


def test_json_serialization(sample_schema):
    result = json.loads(
        sample_schema.model_dump_json()
    )

    assert result == {
        "dialect": "duckdb",
        "tables": [
            {
                "table_name": "sales",
                "columns": [
                    {
                        "column_name": "revenue",
                        "data_type": "BIGINT"
                    }
                ]
            }
        ]
    }


def test_json_round_trip(sample_schema):
    serialized = sample_schema.model_dump_json()

    restored = DatabaseSchema.model_validate_json(
        serialized
    )

    assert restored == sample_schema
