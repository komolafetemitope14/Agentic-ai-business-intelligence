import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api.routes.datasets import (
    get_storage_service,
)
from backend.app.services.storage import (
    DatasetStorageService,
)


BASE_URL = "/api/v1/datasets"
UPLOAD_URL = f"{BASE_URL}/upload"

NONEXISTENT_ID = (
    "00000000-0000-4000-8000-000000000000"
)

SAMPLE_CSV = (
    "order_id,product,revenue\n"
    + "".join(
        f"{order_id},Laptop,1200\n"
        for order_id in range(1001, 1021)
    )
).encode("utf-8")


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


@pytest.fixture
def dataset_id(client):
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

    return response.json()["dataset_id"]


def test_get_dataset_metadata(client, dataset_id):
    response = client.get(
        f"{BASE_URL}/{dataset_id}"
    )

    assert response.status_code == 200

    result = response.json()
    summary = result["summary"]

    assert result["dataset_id"] == dataset_id
    assert summary["row_count"] == 20
    assert summary["column_count"] == 3

    assert summary["columns"] == [
        "order_id",
        "product",
        "revenue"
    ]

    assert summary["missing_values"] == {
        "order_id": 0,
        "product": 0,
        "revenue": 0
    }


def test_default_preview(client, dataset_id):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/preview"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["dataset_id"] == dataset_id
    assert result["total_rows"] == 20
    assert result["limit"] == 10
    assert result["offset"] == 0
    assert result["returned_rows"] == 10
    assert result["has_more"] is True

    assert len(result["records"]) == 10

    assert result["records"][0] == {
        "order_id": 1001,
        "product": "Laptop",
        "revenue": 1200
    }


@pytest.mark.parametrize(
    "offset,expected_ids,expected_has_more",
    [
        (
            0,
            [1001, 1002, 1003, 1004, 1005],
            True
        ),
        (
            5,
            [1006, 1007, 1008, 1009, 1010],
            True
        ),
        (
            15,
            [1016, 1017, 1018, 1019, 1020],
            False
        )
    ],
    ids=["first-page", "middle-page", "final-page"]
)
def test_preview_pagination(
    client,
    dataset_id,
    offset,
    expected_ids,
    expected_has_more
):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/preview",
        params={
            "limit": 5,
            "offset": offset
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_rows"] == 20
    assert result["limit"] == 5
    assert result["offset"] == offset
    assert result["returned_rows"] == 5

    assert result["has_more"] is expected_has_more

    actual_ids = [
        record["order_id"]
        for record in result["records"]
    ]

    assert actual_ids == expected_ids


def test_preview_offset_beyond_dataset(
    client,
    dataset_id
):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/preview",
        params={
            "limit": 5,
            "offset": 100
        }
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_rows"] == 20
    assert result["offset"] == 100
    assert result["returned_rows"] == 0
    assert result["has_more"] is False
    assert result["records"] == []


def test_preview_missing_values(client):
    csv_content = (
        b"product,revenue\n"
        b"Laptop,1200\n"
        b"Monitor,\n"
    )

    upload_response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                "missing-values.csv",
                csv_content,
                "text/csv"
            )
        }
    )

    assert upload_response.status_code == 201

    upload_result = upload_response.json()

    assert (
        upload_result["summary"]
        ["missing_values"]["revenue"]
    ) == 1

    dataset_id = upload_result["dataset_id"]

    response = client.get(
        f"{BASE_URL}/{dataset_id}/preview"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["returned_rows"] == 2

    assert result["records"][0]["revenue"] == 1200

    assert result["records"][1] == {
        "product": "Monitor",
        "revenue": None
    }


@pytest.mark.parametrize(
    "suffix",
    ["", "/preview"],
    ids=["metadata", "preview"]
)
def test_nonexistent_dataset(client, suffix):
    response = client.get(
        f"{BASE_URL}/{NONEXISTENT_ID}{suffix}"
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Dataset not found."
    )


@pytest.mark.parametrize(
    "suffix",
    ["", "/preview"],
    ids=["metadata", "preview"]
)
def test_invalid_dataset_id(client, suffix):
    response = client.get(
        f"{BASE_URL}/invalid-id{suffix}"
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["path", "dataset_id"]
        for error in errors
    )


@pytest.mark.parametrize(
    "params,invalid_parameter",
    [
        ({"limit": 0}, "limit"),
        ({"limit": 101}, "limit"),
        ({"offset": -1}, "offset")
    ],
    ids=[
        "zero-limit",
        "excessive-limit",
        "negative-offset"
    ]
)
def test_invalid_pagination_parameters(
    client,
    dataset_id,
    params,
    invalid_parameter
):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/preview",
        params=params
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == [
            "query",
            invalid_parameter
        ]
        for error in errors
    )


def test_maximum_preview_limit(client, dataset_id):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/preview",
        params={"limit": 100}
    )

    assert response.status_code == 200

    result = response.json()

    assert result["limit"] == 100
    assert result["total_rows"] == 20
    assert result["returned_rows"] == 20
    assert len(result["records"]) == 20
    assert result["has_more"] is False
