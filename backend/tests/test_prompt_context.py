import json

from unittest.mock import Mock

import pytest

from backend.app.schemas.database import (
    ColumnSchema,
    TableSchema,
    DatabaseSchema,
)

from backend.app.services.prompt_context import (
    PromptContextService,
)

from backend.app.services.schema_context import (
    SchemaContextService,
    SchemaContextError,
)

from backend.app.services.schema_security import (
    SchemaSecurityError,
)

from backend.app.services.dataset_schema import (
    DatasetSchemaService,
)


@pytest.fixture
def service():

    return PromptContextService()


@pytest.fixture
def schema():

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
                )
            ),
        )
    )


def test_context_returns_dictionary(service, schema):

    result = service.build_schema_context(schema)

    assert isinstance(result, dict)


def test_context_preserves_dialect(service, schema):

    result = service.build_schema_context(schema)

    assert result["dialect"] == "duckdb"


def test_context_preserves_table_name(service, schema):

    result = service.build_schema_context(schema)

    assert result["tables"][0]["table_name"] == "sales"


def test_context_preserves_column_names(service, schema):

    result = service.build_schema_context(schema)

    columns = result["tables"][0]["columns"]

    assert [
        column["column_name"]
        for column in columns
    ] == ["product", "revenue"]


def test_context_preserves_data_types(service, schema):

    result = service.build_schema_context(schema)

    columns = result["tables"][0]["columns"]

    assert [
        column["data_type"]
        for column in columns
    ] == ["VARCHAR", "BIGINT"]


def test_context_matches_original_schema(service, schema):

    result = service.build_schema_context(schema)

    assert result == json.loads(
        schema.model_dump_json()
    )


def test_context_is_json_serializable(service, schema):

    result = service.build_schema_context(schema)

    restored = json.loads(json.dumps(result))

    assert restored == result


def test_context_supports_nested_payload(service, schema):

    result = service.build_schema_context(schema)

    payload = {
        "database_schema": result,
        "business_question": "What is total revenue?"
    }

    restored = json.loads(json.dumps(payload))

    assert isinstance(
        restored["database_schema"],
        dict
    )

    assert restored["database_schema"] == result


def test_context_is_deterministic(service, schema):

    first = service.build_schema_context(schema)

    second = service.build_schema_context(schema)

    assert first == second


def test_context_does_not_mutate_schema(service, schema):

    original = schema.model_dump_json()

    service.build_schema_context(schema)

    assert schema.model_dump_json() == original


def test_context_returns_independent_objects(service, schema):

    first = service.build_schema_context(schema)

    first["tables"].clear()

    second = service.build_schema_context(schema)

    assert len(second["tables"]) == 1


def test_rejects_empty_schema(service):

    with pytest.raises(SchemaContextError):

        service.build_schema_context(
            DatabaseSchema()
        )


@pytest.mark.parametrize(
    "invalid_schema",
    [
        None,
        {},
        "sales",
        123,
        [],
    ]
)
def test_rejects_invalid_schema(service, invalid_schema):

    with pytest.raises(SchemaSecurityError):

        service.build_schema_context(
            invalid_schema
        )


@pytest.mark.parametrize(
    "table_name",
    [
        "sales;DROP",
        "sales--comment",
        "sales table",
    ]
)
def test_rejects_unsafe_table_names(service, table_name):

    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name=table_name,
                columns=(
                    ColumnSchema(
                        column_name="revenue",
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )

    with pytest.raises(SchemaSecurityError):

        service.build_schema_context(schema)


@pytest.mark.parametrize(
    "column_name",
    [
        "Revenue;Total",
        "Revenue--Total",
        "Revenue\u200bTotal",
        "a" * 129,
    ]
)
def test_rejects_unsafe_column_names(service, column_name):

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

    with pytest.raises(SchemaSecurityError):

        service.build_schema_context(schema)


@pytest.mark.parametrize(
    "column_name",
    [
        "Total Revenue",
        "Revenue_₦",
        "客户名称",
    ]
)
def test_preserves_international_identifiers(
    service,
    column_name
):

    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name=column_name,
                        data_type="VARCHAR"
                    ),
                )
            ),
        )
    )

    result = service.build_schema_context(schema)

    assert (
        result["tables"][0]["columns"][0]["column_name"]
        == column_name
    )


def test_respects_custom_context_limit(schema):

    service = PromptContextService(
        context_service=SchemaContextService(
            max_context_characters=10
        )
    )

    with pytest.raises(
        SchemaContextError,
        match="maximum context size"
    ):

        service.build_schema_context(schema)


def test_accepts_custom_context_service(schema):

    context_service = Mock(
        spec=SchemaContextService
    )

    context_service.build_context.return_value = (
        schema.model_dump_json()
    )

    service = PromptContextService(
        context_service=context_service
    )

    result = service.build_schema_context(schema)

    context_service.build_context.assert_called_once_with(
        schema
    )

    assert result == json.loads(
        schema.model_dump_json()
    )


def test_security_validation_precedes_serialization():

    context_service = Mock(
        spec=SchemaContextService
    )

    service = PromptContextService(
        context_service=context_service
    )

    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="Revenue;Total",
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )

    with pytest.raises(SchemaSecurityError):

        service.build_schema_context(schema)

    context_service.build_context.assert_not_called()


def test_supports_multiple_tables(service, schema):

    employee_table = TableSchema(
        table_name="employees",
        columns=(
            ColumnSchema(
                column_name="salary",
                data_type="BIGINT"
            ),
        )
    )

    combined_schema = DatabaseSchema(
        tables=schema.tables + (employee_table,)
    )

    result = service.build_schema_context(
        combined_schema
    )

    assert len(result["tables"]) == 2

    assert [
        table["table_name"]
        for table in result["tables"]
    ] == ["sales", "employees"]


@pytest.mark.parametrize(
    "csv_content, expected_columns, private_value",
    [
        (
            "product,revenue\nSyntheticLaptop,1200\n",
            ["product", "revenue"],
            "SyntheticLaptop",
        ),
        (
            "employee_id,department,salary\n"
            "1,SyntheticEngineering,85000\n",
            ["employee_id", "department", "salary"],
            "SyntheticEngineering",
        ),
        (
            "shipment_id,destination,delivery_days\n"
            "1,SyntheticLagos,3\n",
            [
                "shipment_id",
                "destination",
                "delivery_days",
            ],
            "SyntheticLagos",
        ),
        (
            "transaction_id,account,amount\n"
            "1,SyntheticOperatingAccount,15000.50\n",
            ["transaction_id", "account", "amount"],
            "SyntheticOperatingAccount",
        ),
    ]
)
def test_dynamic_context_across_industries(
    service,
    tmp_path,
    csv_content,
    expected_columns,
    private_value
):

    file_path = tmp_path / "business.csv"

    file_path.write_text(
        csv_content,
        encoding="utf-8"
    )

    dataset_result = (
        DatasetSchemaService().prepare_dataset(file_path)
    )

    context = service.build_schema_context(
        dataset_result.schema
    )

    actual_columns = [
        column["column_name"]
        for column in context["tables"][0]["columns"]
    ]

    assert actual_columns == expected_columns

    assert context == json.loads(
        dataset_result.context
    )

    assert private_value not in json.dumps(
        context,
        ensure_ascii=False
    )
