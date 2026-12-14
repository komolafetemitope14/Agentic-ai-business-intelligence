import pandas as pd
import pytest

from backend.app.services.ingestion import (
    DataIngestionError,
    DataIngestionService,
)


service = DataIngestionService()


def test_load_valid_csv(tmp_path):
    csv_file = tmp_path / "sales.csv"

    csv_file.write_text(
        "product,revenue\n"
        "Laptop,1200\n"
        "Monitor,350\n"
    )

    dataframe = service.load_csv(csv_file)

    assert isinstance(dataframe, pd.DataFrame)
    assert dataframe.shape == (2, 2)
    assert dataframe["revenue"].sum() == 1550


def test_load_missing_file(tmp_path):
    csv_file = tmp_path / "missing.csv"

    with pytest.raises(
        DataIngestionError,
        match="Dataset not found"
    ):
        service.load_csv(csv_file)


def test_load_unsupported_file(tmp_path):
    text_file = tmp_path / "sales.txt"
    text_file.write_text("product,revenue")

    with pytest.raises(
        DataIngestionError,
        match="Only CSV files are supported"
    ):
        service.load_csv(text_file)


def test_load_empty_csv(tmp_path):
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text("")

    with pytest.raises(
        DataIngestionError,
        match="CSV file is empty"
    ):
        service.load_csv(csv_file)


def test_load_csv_without_records(tmp_path):
    csv_file = tmp_path / "sales.csv"
    csv_file.write_text("product,revenue\n")

    with pytest.raises(
        DataIngestionError,
        match="dataset contains no records"
    ):
        service.load_csv(csv_file)


def test_get_dataset_summary():
    dataframe = pd.DataFrame({
        "product": ["Laptop", "Monitor"],
        "revenue": [1200, None]
    })

    summary = service.get_dataset_summary(dataframe)

    assert summary["row_count"] == 2
    assert summary["column_count"] == 2
    assert summary["columns"] == ["product", "revenue"]
    assert summary["missing_values"]["product"] == 0
    assert summary["missing_values"]["revenue"] == 1
    assert "revenue" in summary["data_types"]
