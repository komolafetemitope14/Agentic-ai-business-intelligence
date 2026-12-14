from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes.datasets import (
    MAX_FILE_SIZE,
    get_storage_service,
)
from backend.app.services.storage import (
    DatasetStorageService,
)


UPLOAD_URL = "/api/v1/datasets/upload"

SAMPLE_CSV = (
    b"product,revenue\n"
    b"Laptop,1200\n"
    b"Monitor,350\n"
)


@pytest.fixture
def storage(tmp_path):
    return DatasetStorageService(
        upload_directory=tmp_path / "uploads"
    )


@pytest.fixture
def client(storage):
    app.dependency_overrides[
        get_storage_service
    ] = lambda: storage

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(
            get_storage_service,
            None
        )


def test_successful_upload(client):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "sales.csv",
                SAMPLE_CSV,
                "text/csv"
            )
        }
    )

    assert response.status_code == 201

    result = response.json()

    assert result["message"] == (
        "Dataset uploaded successfully."
    )

    assert result["filename"] == "sales.csv"

    assert result["file_size_bytes"] == len(
        SAMPLE_CSV
    )

    assert result["summary"]["row_count"] == 2
    assert result["summary"]["column_count"] == 2

    assert result["summary"]["columns"] == [
        "product",
        "revenue"
    ]

    assert UUID(result["dataset_id"]).version == 4


def test_uploaded_file_persistence(client, storage):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "sales.csv",
                SAMPLE_CSV,
                "text/csv"
            )
        }
    )

    assert response.status_code == 201

    dataset_id = response.json()["dataset_id"]

    file_path = storage.get_dataset_path(
        dataset_id
    )

    assert file_path.is_file()
    assert file_path.read_bytes() == SAMPLE_CSV


def test_duplicate_filenames(client, storage):
    first_response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "sales.csv",
                SAMPLE_CSV,
                "text/csv"
            )
        }
    )

    second_response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "sales.csv",
                SAMPLE_CSV,
                "text/csv"
            )
        }
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    first_id = first_response.json()["dataset_id"]
    second_id = second_response.json()["dataset_id"]

    assert first_id != second_id

    assert len(
        list(storage.upload_directory.glob("*.csv"))
    ) == 2


def test_unsupported_file_type(client, storage):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "sales.txt",
                b"Invalid file type",
                "text/plain"
            )
        }
    )

    assert response.status_code == 415

    assert response.json()["detail"] == (
        "Only CSV files are supported."
    )

    assert not list(
        storage.upload_directory.iterdir()
    )


def test_empty_file(client, storage):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "empty.csv",
                b"",
                "text/csv"
            )
        }
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "The uploaded file is empty."
    )

    assert not list(
        storage.upload_directory.iterdir()
    )


def test_missing_file(client):
    response = client.post(UPLOAD_URL)

    assert response.status_code == 422


def test_oversized_file(client, storage):
    oversized_content = b"x" * (
        MAX_FILE_SIZE + 1
    )

    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "large.csv",
                oversized_content,
                "text/csv"
            )
        }
    )

    assert response.status_code == 413

    assert response.json()["detail"] == (
        "File size exceeds the 5 MiB limit."
    )

    assert not list(
        storage.upload_directory.iterdir()
    )


def test_header_only_csv(client, storage):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "header-only.csv",
                b"product,revenue\n",
                "text/csv"
            )
        }
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "The dataset contains no records."
    )

    assert not list(
        storage.upload_directory.iterdir()
    )


def test_malformed_csv(client, storage):
    malformed_content = (
        b"product,revenue\n"
        b"Laptop,1200\n"
        b"Monitor,350,unexpected\n"
    )

    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "malformed.csv",
                malformed_content,
                "text/csv"
            )
        }
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "The CSV file contains invalid formatting."
    )

    assert not list(
        storage.upload_directory.iterdir()
    )


def test_unsafe_filename(client, storage):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "../../sales.csv",
                SAMPLE_CSV,
                "text/csv"
            )
        }
    )

    assert response.status_code == 201

    dataset_id = response.json()["dataset_id"]

    file_path = storage.get_dataset_path(
        dataset_id
    )

    assert file_path.parent.resolve() == (
        storage.upload_directory.resolve()
    )

    assert file_path.name == f"{dataset_id}.csv"

    assert file_path.read_bytes() == SAMPLE_CSV
