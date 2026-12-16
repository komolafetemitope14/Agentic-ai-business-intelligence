import json

from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from backend.app.schemas.database import (
    DatabaseSchema,
)

from backend.app.services.database import (
    DatabaseService,
)

from backend.app.services.ingestion import (
    DataIngestionError,
)

from backend.app.services.schema_context import (
    SchemaContextError,
)

from backend.app.services.schema_security import (
    SchemaSecurityError,
)

from backend.app.services.dataset_schema import (
    DatasetSchemaResult,
    DatasetSchemaService,
)


@pytest.fixture
def service():
    return DatasetSchemaService()


@pytest.fixture
def dataset_path(tmp_path):
    path = tmp_path / "business.csv"

    path.write_text(
        "product,revenue,profit\n"
        "Laptop,1200,300\n"
        "Monitor,350,100\n",
        encoding="utf-8"
    )

    return path


def test_prepare_dataset_returns_result(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    assert isinstance(result, DatasetSchemaResult)


def test_result_contains_database_schema(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    assert isinstance(result.schema, DatabaseSchema)


def test_result_contains_context_string(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    assert isinstance(result.context, str)


def test_database_dialect(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    assert result.schema.dialect == "duckdb"


def test_dataset_table_name(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    assert len(result.schema.tables) == 1

    assert result.schema.tables[0].table_name == "sales"


def test_dataset_column_names(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    names = [
        column.column_name
        for column in result.schema.tables[0].columns
    ]

    assert names == [
        "product",
        "revenue",
        "profit"
    ]


def test_context_is_valid_json(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    parsed = json.loads(result.context)

    assert parsed["dialect"] == "duckdb"


def test_context_matches_schema(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    restored = DatabaseSchema.model_validate_json(
        result.context
    )

    assert restored == result.schema


def test_context_excludes_business_records(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    assert "Laptop" not in result.context
    assert "Monitor" not in result.context
    assert "1200" not in result.context


def test_result_is_immutable(
    service,
    dataset_path
):
    result = service.prepare_dataset(dataset_path)

    with pytest.raises(FrozenInstanceError):
        result.context = "modified"


def test_string_file_path(
    service,
    dataset_path
):
    result = service.prepare_dataset(
        str(dataset_path)
    )

    assert len(result.schema.tables) == 1


def test_missing_dataset(
    service,
    tmp_path
):
    with pytest.raises(DataIngestionError):

        service.prepare_dataset(
            tmp_path / "missing.csv"
        )


def test_empty_dataset(
    service,
    tmp_path
):
    path = tmp_path / "empty.csv"

    path.write_text("", encoding="utf-8")

    with pytest.raises(DataIngestionError):
        service.prepare_dataset(path)


def test_header_only_dataset(
    service,
    tmp_path
):
    path = tmp_path / "header.csv"

    path.write_text(
        "product,revenue\n",
        encoding="utf-8"
    )

    with pytest.raises(DataIngestionError):
        service.prepare_dataset(path)


def test_unsupported_file_type(
    service,
    tmp_path
):
    path = tmp_path / "business.txt"

    path.write_text(
        "product,revenue\nLaptop,1200\n",
        encoding="utf-8"
    )

    with pytest.raises(DataIngestionError):
        service.prepare_dataset(path)


@pytest.mark.parametrize(
    "column_name",
    [
        "Revenue;Total",
        "Revenue--Total",
        "Revenue\u200bTotal",
        "a" * 129,
    ]
)
def test_unsafe_dataset_identifiers(
    service,
    tmp_path,
    column_name
):
    path = tmp_path / "unsafe.csv"

    dataframe = pd.DataFrame({
        column_name: [100, 200]
    })

    dataframe.to_csv(
        path,
        index=False
    )

    with pytest.raises(SchemaSecurityError):
        service.prepare_dataset(path)


def test_valid_international_identifiers(
    service,
    tmp_path
):
    path = tmp_path / "international.csv"

    dataframe = pd.DataFrame({
        "Total Revenue": [100, 200],
        "Revenue_₦": [100, 200],
        "客户名称": ["Customer A", "Customer B"],
    })

    dataframe.to_csv(
        path,
        index=False
    )

    result = service.prepare_dataset(path)

    names = [
        column.column_name
        for column in result.schema.tables[0].columns
    ]

    assert names == [
        "Total Revenue",
        "Revenue_₦",
        "客户名称"
    ]


def test_security_failure_prevents_context_generation(
    service,
    tmp_path,
    monkeypatch
):
    path = tmp_path / "unsafe.csv"

    path.write_text(
        "Revenue;Total\n100\n",
        encoding="utf-8"
    )

    build_context = Mock()

    monkeypatch.setattr(
        service.context_service,
        "build_context",
        build_context
    )

    with pytest.raises(SchemaSecurityError):
        service.prepare_dataset(path)

    build_context.assert_not_called()


def test_prepare_existing_database(service):
    with DatabaseService() as database:

        database.create_table(
            "sales",
            pd.DataFrame({
                "revenue": [100, 200]
            })
        )

        result = service.prepare_database(database)

        assert result.schema.tables[0].table_name == "sales"


def test_prepare_multiple_tables(service):
    with DatabaseService() as database:

        database.create_table(
            "sales",
            pd.DataFrame({
                "revenue": [100, 200]
            })
        )

        database.create_table(
            "customers",
            pd.DataFrame({
                "customer_id": [1, 2]
            })
        )

        result = service.prepare_database(database)

        names = {
            table.table_name
            for table in result.schema.tables
        }

        assert names == {
            "sales",
            "customers"
        }


def test_empty_database_rejected(service):
    with DatabaseService() as database:

        with pytest.raises(SchemaContextError):
            service.prepare_database(database)


def test_existing_database_remains_open(service):
    with DatabaseService() as database:

        database.create_table(
            "sales",
            pd.DataFrame({
                "revenue": [100, 200]
            })
        )

        service.prepare_database(database)

        result = database.execute_query(
            "SELECT SUM(revenue) AS total FROM sales"
        )

        assert result.iloc[0]["total"] == 300


def test_existing_database_data_preserved(service):
    with DatabaseService() as database:

        database.create_table(
            "sales",
            pd.DataFrame({
                "revenue": [100, 200]
            })
        )

        before = database.execute_query(
            "SELECT * FROM sales"
        )

        service.prepare_database(database)

        after = database.execute_query(
            "SELECT * FROM sales"
        )

        pd.testing.assert_frame_equal(
            before,
            after
        )


def test_dataset_file_is_not_modified(
    service,
    dataset_path
):
    before = dataset_path.read_bytes()

    service.prepare_dataset(dataset_path)

    assert dataset_path.read_bytes() == before


def test_context_generation_is_deterministic(
    service,
    dataset_path
):
    first = service.prepare_dataset(dataset_path)

    second = service.prepare_dataset(dataset_path)

    assert first.schema == second.schema
    assert first.context == second.context


def test_real_sales_dataset(service):
    project_root = Path(
        __file__
    ).resolve().parents[2]

    path = project_root / "data" / "samples" / "sales.csv"

    result = service.prepare_dataset(path)

    assert len(result.schema.tables) == 1
    assert len(result.schema.tables[0].columns) == 10

    assert "Laptop" not in result.context
    assert "33820" not in result.context
