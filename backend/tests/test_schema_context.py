import json

import pandas as pd
import pytest

from backend.app.schemas.database import (
    ColumnSchema,
    TableSchema,
    DatabaseSchema,
)

from backend.app.services.database import (
    DatabaseService,
)

from backend.app.services.schema_discovery import (
    SchemaDiscoveryService,
)

from backend.app.services.schema_context import (
    SchemaContextError,
    SchemaContextService,
)


@pytest.fixture
def sample_schema():
    return DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="product",
                        data_type="VARCHAR"
                    ),
                    ColumnSchema(
                        column_name="revenue",
                        data_type="BIGINT"
                    ),
                    ColumnSchema(
                        column_name="profit",
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )


@pytest.fixture
def service():
    return SchemaContextService()


def test_build_context_returns_string(
    service,
    sample_schema
):
    context = service.build_context(sample_schema)

    assert isinstance(context, str)
    assert context


def test_context_is_valid_json(
    service,
    sample_schema
):
    context = service.build_context(sample_schema)

    result = json.loads(context)

    assert isinstance(result, dict)


def test_context_contains_database_dialect(
    service,
    sample_schema
):
    result = json.loads(
        service.build_context(sample_schema)
    )

    assert result["dialect"] == "duckdb"


def test_context_contains_table_name(
    service,
    sample_schema
):
    result = json.loads(
        service.build_context(sample_schema)
    )

    assert result["tables"][0]["table_name"] == "sales"


def test_context_contains_column_names(
    service,
    sample_schema
):
    result = json.loads(
        service.build_context(sample_schema)
    )

    columns = result["tables"][0]["columns"]

    assert [
        column["column_name"]
        for column in columns
    ] == [
        "product",
        "revenue",
        "profit"
    ]


def test_context_contains_column_types(
    service,
    sample_schema
):
    result = json.loads(
        service.build_context(sample_schema)
    )

    columns = result["tables"][0]["columns"]

    assert {
        column["column_name"]: column["data_type"]
        for column in columns
    } == {
        "product": "VARCHAR",
        "revenue": "BIGINT",
        "profit": "BIGINT"
    }


def test_context_supports_multiple_tables(
    service,
    sample_schema
):
    customers = TableSchema(
        table_name="customers",
        columns=(
            ColumnSchema(
                column_name="customer_id",
                data_type="BIGINT"
            ),
        )
    )

    schema = DatabaseSchema(
        tables=sample_schema.tables + (customers,)
    )

    result = json.loads(
        service.build_context(schema)
    )

    assert len(result["tables"]) == 2

    assert [
        table["table_name"]
        for table in result["tables"]
    ] == [
        "sales",
        "customers"
    ]


def test_context_preserves_column_names_with_spaces(
    service
):
    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="Total Revenue",
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )

    result = json.loads(
        service.build_context(schema)
    )

    assert (
        result["tables"][0]["columns"][0]["column_name"]
        == "Total Revenue"
    )


def test_context_preserves_special_characters(
    service
):
    column_name = 'Revenue "2026"\nTotal'

    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name=column_name,
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )

    result = json.loads(
        service.build_context(schema)
    )

    assert (
        result["tables"][0]["columns"][0]["column_name"]
        == column_name
    )


def test_context_preserves_unicode(service):
    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="Revenue_₦",
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )

    result = json.loads(
        service.build_context(schema)
    )

    assert (
        result["tables"][0]["columns"][0]["column_name"]
        == "Revenue_₦"
    )


def test_context_is_compact(
    service,
    sample_schema
):
    context = service.build_context(sample_schema)

    formatted = sample_schema.model_dump_json(
        indent=4
    )

    assert len(context) < len(formatted)
    assert "\n" not in context


def test_context_is_deterministic(
    service,
    sample_schema
):
    first = service.build_context(sample_schema)
    second = service.build_context(sample_schema)

    assert first == second


def test_context_round_trip(
    service,
    sample_schema
):
    context = service.build_context(sample_schema)

    restored = DatabaseSchema.model_validate_json(
        context
    )

    assert restored == sample_schema


def test_empty_database_rejected(service):
    with pytest.raises(
        SchemaContextError,
        match="Database schema contains no tables"
    ):
        service.build_context(
            DatabaseSchema()
        )


@pytest.mark.parametrize(
    "invalid_schema",
    [
        None,
        {},
        [],
        "invalid schema",
        123
    ]
)
def test_invalid_schema_rejected(
    service,
    invalid_schema
):
    with pytest.raises(
        SchemaContextError,
        match="A validated database schema is required"
    ):
        service.build_context(invalid_schema)


@pytest.mark.parametrize(
    "invalid_limit",
    [
        0,
        -1,
        1.5,
        True,
        False,
        None,
        "1000"
    ]
)
def test_invalid_context_limit(invalid_limit):
    with pytest.raises(
        SchemaContextError,
        match="Maximum context characters"
    ):
        SchemaContextService(
            max_context_characters=invalid_limit
        )


def test_context_within_size_limit(sample_schema):
    service = SchemaContextService(
        max_context_characters=1000
    )

    context = service.build_context(sample_schema)

    assert len(context) <= 1000


def test_context_exact_size_limit(sample_schema):
    expected = sample_schema.model_dump_json()

    service = SchemaContextService(
        max_context_characters=len(expected)
    )

    context = service.build_context(sample_schema)

    assert context == expected


def test_context_exceeds_size_limit(sample_schema):
    expected = sample_schema.model_dump_json()

    service = SchemaContextService(
        max_context_characters=len(expected) - 1
    )

    with pytest.raises(
        SchemaContextError,
        match="Database schema exceeds the maximum context size"
    ):
        service.build_context(sample_schema)


def test_context_does_not_modify_schema(
    service,
    sample_schema
):
    original = sample_schema.model_dump_json()

    service.build_context(sample_schema)

    assert sample_schema.model_dump_json() == original


def test_serialization_failure(
    service,
    sample_schema,
    monkeypatch
):
    def fail_serialization(self):
        raise RuntimeError(
            "Sensitive internal serialization information"
        )

    monkeypatch.setattr(
        DatabaseSchema,
        "model_dump_json",
        fail_serialization
    )

    with pytest.raises(
        SchemaContextError
    ) as error:
        service.build_context(sample_schema)

    assert str(error.value) == (
        "Unable to serialize database schema."
    )

    assert error.value.__suppress_context__ is True


def test_context_excludes_business_records(service):
    dataframe = pd.DataFrame({
        "customer_name": ["Confidential Customer"],
        "revenue": [987654321]
    })

    with DatabaseService() as database:
        database.create_table(
            "sales",
            dataframe
        )

        schema = SchemaDiscoveryService(
            database
        ).discover_database()

        context = service.build_context(schema)

    assert "customer_name" in context
    assert "revenue" in context

    assert "Confidential Customer" not in context
    assert "987654321" not in context


def test_context_from_real_database(service):
    dataframe = pd.DataFrame({
        "product": ["Laptop", "Monitor"],
        "revenue": [1200, 350]
    })

    with DatabaseService() as database:
        database.create_table(
            "sales",
            dataframe
        )

        schema = SchemaDiscoveryService(
            database
        ).discover_database()

        context = service.build_context(schema)

    restored = DatabaseSchema.model_validate_json(
        context
    )

    assert restored == schema

    assert restored.tables[0].table_name == "sales"

    assert [
        column.column_name
        for column in restored.tables[0].columns
    ] == [
        "product",
        "revenue"
    ]


def test_default_context_limit():
    assert (
        SchemaContextService.DEFAULT_MAX_CONTEXT_CHARACTERS
        == 20_000
    )
