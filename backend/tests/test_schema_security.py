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

from backend.app.services.schema_security import (
    SchemaSecurityError,
    SchemaSecurityService,
)


@pytest.fixture
def service():
    return SchemaSecurityService()


def make_schema(
    table_name="sales",
    column_name="revenue"
):
    return DatabaseSchema(
        tables=(
            TableSchema(
                table_name=table_name,
                columns=(
                    ColumnSchema(
                        column_name=column_name,
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )


@pytest.mark.parametrize(
    "table_name",
    [
        "sales",
        "customer_orders",
        "_sales",
        "sales2026",
        "Sales",
        "a" * 128,
    ]
)
def test_valid_table_names(
    service,
    table_name
):
    service.validate_table_name(table_name)


@pytest.mark.parametrize(
    "table_name",
    [
        "",
        " ",
        " sales",
        "sales ",
        "2026sales",
        "customer orders",
        "sales-data",
        "sales; DROP TABLE sales",
        'sales"',
        "sales\n",
        "sales\u200b",
        "销售",
        "a" * 129,
    ]
)
def test_invalid_table_names(
    service,
    table_name
):
    with pytest.raises(SchemaSecurityError):
        service.validate_table_name(table_name)


@pytest.mark.parametrize(
    "column_name",
    [
        "revenue",
        "Total Revenue",
        "Revenue_₦",
        "2026 Revenue",
        "customer_id",
        "客户名称",
        "Café",
        "Cafe\u0301",
        "Revenue €",
        "a" * 128,
    ]
)
def test_valid_column_names(
    service,
    column_name
):
    service.validate_column_name(column_name)


@pytest.mark.parametrize(
    "column_name",
    [
        "",
        " ",
        " revenue",
        "revenue ",
        "Revenue\nTotal",
        "Revenue\tTotal",
        "Revenue\rTotal",
        "Revenue\x00Total",
        "Revenue\u200bTotal",
        "Revenue\u202eTotal",
        "Revenue\u00a0Total",
        "Revenue;Total",
        'Revenue"Total',
        "Revenue'Total",
        "Revenue--Total",
        "Revenue/*Total*/",
        "Revenue.Total",
        "Revenue(Total)",
        "a" * 129,
    ]
)
def test_invalid_column_names(
    service,
    column_name
):
    with pytest.raises(SchemaSecurityError):
        service.validate_column_name(column_name)


@pytest.mark.parametrize(
    "identifier",
    [
        None,
        123,
        True,
        [],
        {},
    ]
)
def test_non_string_table_names(
    service,
    identifier
):
    with pytest.raises(
        SchemaSecurityError,
        match="Database identifier must be a string"
    ):
        service.validate_table_name(identifier)


@pytest.mark.parametrize(
    "identifier",
    [
        None,
        123,
        True,
        [],
        {},
    ]
)
def test_non_string_column_names(
    service,
    identifier
):
    with pytest.raises(
        SchemaSecurityError,
        match="Database identifier must be a string"
    ):
        service.validate_column_name(identifier)


def test_valid_schema(service):
    schema = make_schema()

    service.validate_schema(schema)


def test_empty_schema(service):
    service.validate_schema(
        DatabaseSchema()
    )


def test_invalid_table_in_schema(service):
    schema = make_schema(
        table_name="invalid table"
    )

    with pytest.raises(SchemaSecurityError):
        service.validate_schema(schema)


def test_invalid_column_in_schema(service):
    schema = make_schema(
        column_name="Revenue;Total"
    )

    with pytest.raises(SchemaSecurityError):
        service.validate_schema(schema)


def test_multiple_valid_tables(service):
    first = make_schema(
        table_name="sales"
    )

    second = make_schema(
        table_name="customers",
        column_name="customer_id"
    )

    schema = DatabaseSchema(
        tables=first.tables + second.tables
    )

    service.validate_schema(schema)


def test_reject_invalid_second_table(service):
    first = make_schema(
        table_name="sales"
    )

    second = make_schema(
        table_name="invalid table"
    )

    schema = DatabaseSchema(
        tables=first.tables + second.tables
    )

    with pytest.raises(SchemaSecurityError):
        service.validate_schema(schema)


def test_reject_invalid_second_column(service):
    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="revenue",
                        data_type="BIGINT"
                    ),
                    ColumnSchema(
                        column_name="profit;total",
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )

    with pytest.raises(SchemaSecurityError):
        service.validate_schema(schema)


@pytest.mark.parametrize(
    "invalid_schema",
    [
        None,
        {},
        [],
        "schema",
        123,
    ]
)
def test_invalid_schema_type(
    service,
    invalid_schema
):
    with pytest.raises(
        SchemaSecurityError,
        match="A validated database schema is required"
    ):
        service.validate_schema(invalid_schema)


def test_schema_is_not_modified(service):
    schema = make_schema(
        column_name="Total Revenue"
    )

    original = schema.model_dump_json()

    service.validate_schema(schema)

    assert schema.model_dump_json() == original


def test_error_does_not_expose_identifier(service):
    identifier = "Confidential;Identifier"

    with pytest.raises(SchemaSecurityError) as error:
        service.validate_column_name(identifier)

    assert identifier not in str(error.value)


def test_real_database_valid_schema(service):
    dataframe = pd.DataFrame({
        "Total Revenue": [1000, 2000],
        "Revenue_₦": [1000, 2000],
    })

    with DatabaseService() as database:

        database.create_table(
            "sales",
            dataframe
        )

        schema = SchemaDiscoveryService(
            database
        ).discover_database()

        service.validate_schema(schema)


def test_real_database_unsupported_column(service):
    dataframe = pd.DataFrame({
        "revenue;total": [1000, 2000],
    })

    with DatabaseService() as database:

        database.create_table(
            "sales",
            dataframe
        )

        schema = SchemaDiscoveryService(
            database
        ).discover_database()

        with pytest.raises(SchemaSecurityError):
            service.validate_schema(schema)


def test_security_validation_preserves_data(service):
    dataframe = pd.DataFrame({
        "revenue": [1000, 2000],
    })

    with DatabaseService() as database:

        database.create_table(
            "sales",
            dataframe
        )

        before = database.execute_query(
            "SELECT * FROM sales"
        )

        schema = SchemaDiscoveryService(
            database
        ).discover_database()

        service.validate_schema(schema)

        after = database.execute_query(
            "SELECT * FROM sales"
        )

        pd.testing.assert_frame_equal(
            before,
            after
        )
