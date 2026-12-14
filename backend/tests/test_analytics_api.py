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

UPLOAD_URL = f"{BASE_URL}/upload"

NONEXISTENT_ID = (
    "00000000-0000-4000-8000-000000000000"
)

ANALYTICS_ENDPOINTS = [
    "metrics",
    "revenue-by-region",
    "revenue-by-product"
]

SAMPLE_CSV = (
    b"order_id,product,region,quantity,revenue,profit\n"
    b"1001,Laptop,Lagos,2,2400,600\n"
    b"1002,Monitor,Abuja,1,350,100\n"
    b"1003,Laptop,Lagos,1,1200,300\n"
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


def upload_csv(
    client,
    content,
    filename="sales.csv"
):
    response = client.post(
        UPLOAD_URL,
        files={
            "file": (
                filename,
                content,
                "text/csv"
            )
        }
    )

    assert response.status_code == 201

    return response.json()["dataset_id"]


@pytest.fixture
def dataset_id(client):
    return upload_csv(
        client,
        SAMPLE_CSV
    )


def test_business_metrics(
    client,
    dataset_id
):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/metrics"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["dataset_id"] == dataset_id

    assert result["metrics"] == {
        "total_revenue": 3950.0,
        "total_profit": 1000.0,
        "total_orders": 3,
        "total_units_sold": 4,
        "average_order_value": 1316.67,
        "profit_margin": 25.32
    }


def test_revenue_by_region(
    client,
    dataset_id
):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/revenue-by-region"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["dataset_id"] == dataset_id

    assert result["revenue_by_region"] == [
        {
            "region": "Lagos",
            "total_revenue": 3600.0
        },
        {
            "region": "Abuja",
            "total_revenue": 350.0
        }
    ]


def test_revenue_by_product(
    client,
    dataset_id
):
    response = client.get(
        f"{BASE_URL}/{dataset_id}/revenue-by-product"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["dataset_id"] == dataset_id

    assert result["revenue_by_product"] == [
        {
            "product": "Laptop",
            "total_revenue": 3600.0
        },
        {
            "product": "Monitor",
            "total_revenue": 350.0
        }
    ]


@pytest.mark.parametrize(
    "endpoint",
    ANALYTICS_ENDPOINTS
)
def test_nonexistent_dataset(
    client,
    endpoint
):
    response = client.get(
        f"{BASE_URL}/{NONEXISTENT_ID}/{endpoint}"
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "Dataset not found."
    )


@pytest.mark.parametrize(
    "endpoint",
    ANALYTICS_ENDPOINTS
)
def test_invalid_dataset_id(
    client,
    endpoint
):
    response = client.get(
        f"{BASE_URL}/invalid-id/{endpoint}"
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == [
            "path",
            "dataset_id"
        ]
        for error in errors
    )


@pytest.mark.parametrize(
    "content,endpoint,expected_detail",
    [
        (
            b"product,revenue\nLaptop,1200\n",
            "metrics",
            "Missing required columns: order_id, profit, quantity"
        ),
        (
            b"product,revenue\nLaptop,invalid\n",
            "revenue-by-product",
            "Column 'revenue' must contain numeric values."
        ),
        (
            b"region,revenue\nLagos,1200\nAbuja,\n",
            "revenue-by-region",
            "Column 'revenue' contains missing values."
        ),
        (
            b"product,revenue\nLaptop,inf\n",
            "revenue-by-product",
            "Column 'revenue' contains non-finite values."
        )
    ],
    ids=[
        "missing-columns",
        "invalid-numeric-values",
        "missing-values",
        "non-finite-values"
    ]
)
def test_invalid_analytical_dataset(
    client,
    content,
    endpoint,
    expected_detail
):
    dataset_id = upload_csv(
        client,
        content
    )

    response = client.get(
        f"{BASE_URL}/{dataset_id}/{endpoint}"
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        expected_detail
    )


def test_dataset_isolation(client):
    first_id = upload_csv(
        client,
        b"product,revenue\nLaptop,1200\n"
    )

    second_id = upload_csv(
        client,
        b"product,revenue\nMonitor,350\n"
    )

    assert first_id != second_id

    first_response = client.get(
        f"{BASE_URL}/{first_id}/revenue-by-product"
    )

    second_response = client.get(
        f"{BASE_URL}/{second_id}/revenue-by-product"
    )

    repeated_response = client.get(
        f"{BASE_URL}/{first_id}/revenue-by-product"
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert repeated_response.status_code == 200

    assert first_response.json()[
        "revenue_by_product"
    ] == [
        {
            "product": "Laptop",
            "total_revenue": 1200.0
        }
    ]

    assert second_response.json()[
        "revenue_by_product"
    ] == [
        {
            "product": "Monitor",
            "total_revenue": 350.0
        }
    ]

    assert repeated_response.json() == (
        first_response.json()
    )


def test_sample_dataset_consistency(client):
    project_root = Path(
        __file__
    ).resolve().parents[2]

    sample_path = (
        project_root
        / "data"
        / "samples"
        / "sales.csv"
    )

    dataset_id = upload_csv(
        client,
        sample_path.read_bytes()
    )

    metrics_response = client.get(
        f"{BASE_URL}/{dataset_id}/metrics"
    )

    region_response = client.get(
        f"{BASE_URL}/{dataset_id}/revenue-by-region"
    )

    product_response = client.get(
        f"{BASE_URL}/{dataset_id}/revenue-by-product"
    )

    assert metrics_response.status_code == 200
    assert region_response.status_code == 200
    assert product_response.status_code == 200

    metrics = metrics_response.json()["metrics"]

    assert metrics == {
        "total_revenue": 33820.0,
        "total_profit": 9000.0,
        "total_orders": 20,
        "total_units_sold": 77,
        "average_order_value": 1691.0,
        "profit_margin": 26.61
    }

    regions = region_response.json()[
        "revenue_by_region"
    ]

    products = product_response.json()[
        "revenue_by_product"
    ]

    regional_total = sum(
        item["total_revenue"]
        for item in regions
    )

    product_total = sum(
        item["total_revenue"]
        for item in products
    )

    assert regional_total == pytest.approx(
        metrics["total_revenue"]
    )

    assert product_total == pytest.approx(
        metrics["total_revenue"]
    )
