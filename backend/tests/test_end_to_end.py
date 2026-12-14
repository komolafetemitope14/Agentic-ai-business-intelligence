from pathlib import Path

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

PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

SAMPLE_DATASET = (
    PROJECT_ROOT
    / "data"
    / "samples"
    / "sales.csv"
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


def upload_dataset(
    client,
    content,
    filename="sales.csv"
):
    response = client.post(
        f"{BASE_URL}/upload",
        files={
            "file": (
                filename,
                content,
                "text/csv"
            )
        }
    )

    assert response.status_code == 201

    return response.json()


def test_complete_business_analytics_workflow(
    client,
    storage
):
    health_response = client.get("/health")

    assert health_response.status_code == 200
    assert health_response.json() == {
        "status": "healthy"
    }

    upload_result = upload_dataset(
        client,
        SAMPLE_DATASET.read_bytes()
    )

    dataset_id = upload_result["dataset_id"]

    assert upload_result["summary"]["row_count"] == 20
    assert upload_result["summary"]["column_count"] == 10

    assert storage.get_dataset_path(
        dataset_id
    ).is_file()

    metadata_response = client.get(
        f"{BASE_URL}/{dataset_id}"
    )

    assert metadata_response.status_code == 200

    metadata = metadata_response.json()

    assert metadata["dataset_id"] == dataset_id

    assert metadata["summary"] == (
        upload_result["summary"]
    )

    records = []

    for offset in range(0, 20, 5):
        preview_response = client.get(
            f"{BASE_URL}/{dataset_id}/preview",
            params={
                "limit": 5,
                "offset": offset
            }
        )

        assert preview_response.status_code == 200

        preview = preview_response.json()

        assert preview["dataset_id"] == dataset_id
        assert preview["total_rows"] == 20
        assert preview["returned_rows"] == 5

        assert preview["has_more"] is (
            offset + 5 < 20
        )

        records.extend(
            preview["records"]
        )

    assert len(records) == 20

    order_ids = {
        record["order_id"]
        for record in records
    }

    assert len(order_ids) == 20

    metrics_response = client.get(
        f"{BASE_URL}/{dataset_id}/metrics"
    )

    assert metrics_response.status_code == 200

    metrics = metrics_response.json()["metrics"]

    assert metrics == {
        "total_revenue": 33820.0,
        "total_profit": 9000.0,
        "total_orders": 20,
        "total_units_sold": 77,
        "average_order_value": 1691.0,
        "profit_margin": 26.61
    }

    assert sum(
        record["revenue"]
        for record in records
    ) == pytest.approx(
        metrics["total_revenue"]
    )

    assert sum(
        record["profit"]
        for record in records
    ) == pytest.approx(
        metrics["total_profit"]
    )

    assert sum(
        record["quantity"]
        for record in records
    ) == metrics["total_units_sold"]

    region_response = client.get(
        f"{BASE_URL}/{dataset_id}/revenue-by-region"
    )

    assert region_response.status_code == 200

    regions = region_response.json()[
        "revenue_by_region"
    ]

    assert len(regions) == 5

    assert regions[0] == {
        "region": "Lagos",
        "total_revenue": 14110.0
    }

    product_response = client.get(
        f"{BASE_URL}/{dataset_id}/revenue-by-product"
    )

    assert product_response.status_code == 200

    products = product_response.json()[
        "revenue_by_product"
    ]

    assert len(products) == 7

    assert products[0] == {
        "product": "Laptop",
        "total_revenue": 14400.0
    }

    regional_total = sum(
        region["total_revenue"]
        for region in regions
    )

    product_total = sum(
        product["total_revenue"]
        for product in products
    )

    assert regional_total == pytest.approx(
        metrics["total_revenue"]
    )

    assert product_total == pytest.approx(
        metrics["total_revenue"]
    )


def test_invalid_upload_recovery(
    client,
    storage
):
    invalid_response = client.post(
        f"{BASE_URL}/upload",
        files={
            "file": (
                "empty.csv",
                b"",
                "text/csv"
            )
        }
    )

    assert invalid_response.status_code == 400

    assert list(
        storage.upload_directory.glob("*.csv")
    ) == []

    valid_result = upload_dataset(
        client,
        SAMPLE_DATASET.read_bytes()
    )

    dataset_id = valid_result["dataset_id"]

    metrics_response = client.get(
        f"{BASE_URL}/{dataset_id}/metrics"
    )

    assert metrics_response.status_code == 200

    assert metrics_response.json()[
        "metrics"
    ]["total_revenue"] == 33820.0

    assert len(
        list(
            storage.upload_directory.glob("*.csv")
        )
    ) == 1


def test_incompatible_dataset_workflow(client):
    upload_result = upload_dataset(
        client,
        (
            b"employee,department,salary\n"
            b"Alice,Engineering,5000\n"
            b"Bob,Finance,4500\n"
        ),
        filename="employees.csv"
    )

    dataset_id = upload_result["dataset_id"]

    metadata_response = client.get(
        f"{BASE_URL}/{dataset_id}"
    )

    assert metadata_response.status_code == 200

    assert metadata_response.json()[
        "summary"
    ]["row_count"] == 2

    preview_response = client.get(
        f"{BASE_URL}/{dataset_id}/preview"
    )

    assert preview_response.status_code == 200

    assert preview_response.json()[
        "returned_rows"
    ] == 2

    metrics_response = client.get(
        f"{BASE_URL}/{dataset_id}/metrics"
    )

    assert metrics_response.status_code == 422

    assert metrics_response.json()["detail"] == (
        "Missing required columns: "
        "order_id, profit, quantity, revenue"
    )

    repeated_preview = client.get(
        f"{BASE_URL}/{dataset_id}/preview"
    )

    assert repeated_preview.status_code == 200

    assert repeated_preview.json() == (
        preview_response.json()
    )


def test_dataset_persistence_across_clients(
    client,
    storage
):
    upload_result = upload_dataset(
        client,
        SAMPLE_DATASET.read_bytes()
    )

    dataset_id = upload_result["dataset_id"]

    original_response = client.get(
        f"{BASE_URL}/{dataset_id}/metrics"
    )

    assert original_response.status_code == 200

    new_storage = DatasetStorageService(
        upload_directory=storage.upload_directory
    )

    app.dependency_overrides[
        get_storage_service
    ] = lambda: new_storage

    try:
        with TestClient(app) as new_client:
            metadata_response = new_client.get(
                f"{BASE_URL}/{dataset_id}"
            )

            assert metadata_response.status_code == 200

            metrics_response = new_client.get(
                f"{BASE_URL}/{dataset_id}/metrics"
            )

            assert metrics_response.status_code == 200

            assert metrics_response.json() == (
                original_response.json()
            )

    finally:
        app.dependency_overrides[
            get_storage_service
        ] = lambda: storage


def test_openapi_contract(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    expected_paths = {
        "/": "get",
        "/health": "get",
        f"{BASE_URL}/upload": "post",
        f"{BASE_URL}/{{dataset_id}}": "get",
        f"{BASE_URL}/{{dataset_id}}/preview": "get",
        f"{BASE_URL}/{{dataset_id}}/metrics": "get",
        f"{BASE_URL}/{{dataset_id}}/revenue-by-region": "get",
        f"{BASE_URL}/{{dataset_id}}/revenue-by-product": "get"
    }

    for path, method in expected_paths.items():
        assert path in paths
        assert method in paths[path]
