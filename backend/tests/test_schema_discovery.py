from unittest.mock import MagicMock

import pandas as pd
import pytest

from backend.app.schemas.database import (
    ColumnSchema,
    TableSchema,
    DatabaseSchema,
)

from backend.app.services.database import (
    DatabaseError,
    DatabaseService,
)

from backend.app.services.schema_discovery import (
    SchemaDiscoveryError,
    SchemaDiscoveryService,
)


@pytest.fixture
def database():
    with DatabaseService() as service:
        yield service


@pytest.fixture
def sample_dataframe():
    return pd.DataFrame({
        "product": ["Laptop", "Monitor"],
        "revenue": [1200, 350],
        "profit": [300, 100]
    })


@pytest.fixture
def discovery(database):
    return SchemaDiscoveryService(database)


@pytest.fixture
def mock_database():
    return MagicMock(spec=DatabaseService)


def test_discover_single_table(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    table = discovery.discover_table("sales")

    assert isinstance(table, TableSchema)
    assert table.table_name == "sales"
    assert len(table.columns) == 3


def test_discovered_column_models(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    table = discovery.discover_table("sales")

    assert all(
        isinstance(column, ColumnSchema)
        for column in table.columns
    )


def test_discovered_column_names(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    table = discovery.discover_table("sales")

    assert [
        column.column_name
        for column in table.columns
    ] == [
        "product",
        "revenue",
        "profit"
    ]


def test_discovered_column_types(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    table = discovery.discover_table("sales")

    assert {
        column.column_name: column.data_type
        for column in table.columns
    } == {
        "product": "VARCHAR",
        "revenue": "BIGINT",
        "profit": "BIGINT"
    }


def test_discover_database(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    schema = discovery.discover_database()

    assert isinstance(schema, DatabaseSchema)
    assert schema.dialect == "duckdb"
    assert len(schema.tables) == 1
    assert schema.tables[0].table_name == "sales"


def test_discover_empty_database(discovery):
    schema = discovery.discover_database()

    assert isinstance(schema, DatabaseSchema)
    assert schema.tables == ()


def test_discover_multiple_tables(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    database.create_table(
        "customers",
        pd.DataFrame({
            "customer_id": [1, 2],
            "customer_name": ["Alice", "Bob"]
        })
    )

    schema = discovery.discover_database()

    assert len(schema.tables) == 2

    assert {
        table.table_name
        for table in schema.tables
    } == {
        "sales",
        "customers"
    }


def test_deterministic_table_order(
    database,
    discovery,
    sample_dataframe
):
    for name in ("zebra", "Alpha", "middle"):
        database.create_table(
            name,
            sample_dataframe
        )

    schema = discovery.discover_database()

    assert [
        table.table_name
        for table in schema.tables
    ] == [
        "Alpha",
        "middle",
        "zebra"
    ]


def test_discover_different_dataset_structure(
    database,
    discovery
):
    database.create_table(
        "shipments",
        pd.DataFrame({
            "shipment_id": [1, 2],
            "destination": ["Lagos", "Abuja"],
            "shipping_cost": [100.5, 200.5]
        })
    )

    table = discovery.discover_table(
        "shipments"
    )

    assert [
        column.column_name
        for column in table.columns
    ] == [
        "shipment_id",
        "destination",
        "shipping_cost"
    ]


def test_preserve_column_names_with_spaces(
    database,
    discovery
):
    database.create_table(
        "sales",
        pd.DataFrame({
            "Total Revenue": [1000, 2000]
        })
    )

    table = discovery.discover_table("sales")

    assert (
        table.columns[0].column_name
        == "Total Revenue"
    )


def test_nonexistent_table(discovery):
    with pytest.raises(
        SchemaDiscoveryError,
        match="Unable to discover table schema"
    ):
        discovery.discover_table(
            "nonexistent_table"
        )


@pytest.mark.parametrize(
    "table_name",
    [
        "",
        "invalid table",
        "sales; DROP TABLE sales",
        'sales"'
    ]
)
def test_invalid_table_names(
    discovery,
    table_name
):
    with pytest.raises(
        SchemaDiscoveryError,
        match="Unable to discover table schema"
    ):
        discovery.discover_table(table_name)


def test_table_database_error(mock_database):
    mock_database.get_table_schema.side_effect = (
        DatabaseError(
            "Sensitive internal database information"
        )
    )

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError
    ) as error:
        discovery.discover_table("sales")

    assert str(error.value) == (
        "Unable to discover table schema."
    )

    assert (
        "Sensitive internal"
        not in str(error.value)
    )


def test_list_tables_error(mock_database):
    mock_database.list_tables.side_effect = (
        DatabaseError("Internal database failure")
    )

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError,
        match="Unable to discover database tables"
    ):
        discovery.discover_database()


@pytest.mark.parametrize(
    "metadata",
    [
        {},
        {
            "column_name": "revenue"
        },
        {
            "column_name": "",
            "data_type": "BIGINT"
        },
        {
            "column_name": "revenue",
            "data_type": ""
        },
        {
            "column_name": 123,
            "data_type": "BIGINT"
        },
        {
            "column_name": "revenue",
            "data_type": "BIGINT",
            "unexpected": True
        }
    ]
)
def test_invalid_column_metadata(
    mock_database,
    metadata
):
    mock_database.get_table_schema.return_value = [
        metadata
    ]

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError,
        match="Invalid table schema metadata"
    ):
        discovery.discover_table("sales")


def test_empty_column_metadata(mock_database):
    mock_database.get_table_schema.return_value = []

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError,
        match="Invalid table schema metadata"
    ):
        discovery.discover_table("sales")


def test_duplicate_column_metadata(mock_database):
    mock_database.get_table_schema.return_value = [
        {
            "column_name": "revenue",
            "data_type": "BIGINT"
        },
        {
            "column_name": "REVENUE",
            "data_type": "BIGINT"
        }
    ]

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError,
        match="Invalid table schema metadata"
    ):
        discovery.discover_table("sales")


def test_duplicate_table_metadata(mock_database):
    mock_database.list_tables.return_value = [
        "sales",
        "SALES"
    ]

    mock_database.get_table_schema.return_value = [
        {
            "column_name": "revenue",
            "data_type": "BIGINT"
        }
    ]

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError,
        match="Invalid database schema metadata"
    ):
        discovery.discover_database()


def test_database_discovery_propagates_table_error(
    mock_database
):
    mock_database.list_tables.return_value = [
        "sales"
    ]

    mock_database.get_table_schema.side_effect = (
        DatabaseError("Table unavailable")
    )

    discovery = SchemaDiscoveryService(
        mock_database
    )

    with pytest.raises(
        SchemaDiscoveryError,
        match="Unable to discover table schema"
    ):
        discovery.discover_database()


def test_schema_refresh_after_table_replacement(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    original = discovery.discover_table("sales")

    database.create_table(
        "sales",
        pd.DataFrame({
            "region": ["Lagos"],
            "quantity": [10]
        })
    )

    updated = discovery.discover_table("sales")

    assert len(original.columns) == 3
    assert len(updated.columns) == 2

    assert [
        column.column_name
        for column in updated.columns
    ] == [
        "region",
        "quantity"
    ]


def test_schema_json_round_trip(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    schema = discovery.discover_database()

    restored = DatabaseSchema.model_validate_json(
        schema.model_dump_json()
    )

    assert restored == schema


def test_discovery_does_not_modify_data(
    database,
    discovery,
    sample_dataframe
):
    database.create_table(
        "sales",
        sample_dataframe
    )

    before = database.execute_query(
        "SELECT * FROM sales"
    )

    discovery.discover_database()

    after = database.execute_query(
        "SELECT * FROM sales"
    )

    pd.testing.assert_frame_equal(
        before,
        after
    )
