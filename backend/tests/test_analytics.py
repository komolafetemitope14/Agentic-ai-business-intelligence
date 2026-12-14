from pathlib import Path

import pandas as pd
import pytest

from backend.app.services.analytics import AnalyticsService
from backend.app.services.database import DatabaseService
from backend.app.services.ingestion import DataIngestionService


@pytest.fixture
def analytics():
    dataframe = pd.DataFrame({
        "order_id": [1, 2, 3],
        "product": [
            "Laptop",
            "Monitor",
            "Laptop"
        ],
        "region": [
            "Lagos",
            "Abuja",
            "Lagos"
        ],
        "quantity": [2, 1, 1],
        "revenue": [2400, 350, 1200],
        "profit": [600, 100, 300]
    })

    with DatabaseService() as database:
        database.create_table(
            "sales",
            dataframe
        )

        yield AnalyticsService(database)


def test_get_sales_summary(analytics):
    summary = analytics.get_sales_summary()

    assert summary["total_revenue"] == 3950
    assert summary["total_profit"] == 1000
    assert summary["total_orders"] == 3
    assert summary["total_units_sold"] == 4
    assert summary["average_order_value"] == 1316.67
    assert summary["profit_margin"] == 25.32


def test_get_revenue_by_region(analytics):
    results = analytics.get_revenue_by_region()

    assert results == [
        {
            "region": "Lagos",
            "total_revenue": 3600.0
        },
        {
            "region": "Abuja",
            "total_revenue": 350.0
        }
    ]


def test_get_revenue_by_product(analytics):
    results = analytics.get_revenue_by_product()

    assert results == [
        {
            "product": "Laptop",
            "total_revenue": 3600.0
        },
        {
            "product": "Monitor",
            "total_revenue": 350.0
        }
    ]


def test_zero_revenue_summary():
    dataframe = pd.DataFrame({
        "order_id": [1],
        "quantity": [0],
        "revenue": [0],
        "profit": [0]
    })

    with DatabaseService() as database:
        database.create_table(
            "sales",
            dataframe
        )

        service = AnalyticsService(database)

        summary = service.get_sales_summary()

        assert summary["total_revenue"] == 0
        assert summary["total_profit"] == 0
        assert summary["average_order_value"] == 0
        assert summary["profit_margin"] == 0


def test_sample_sales_dataset():
    project_root = Path(
        __file__
    ).resolve().parents[2]

    dataset_path = (
        project_root
        / "data"
        / "samples"
        / "sales.csv"
    )

    ingestion = DataIngestionService()

    dataframe = ingestion.load_csv(
        dataset_path
    )

    with DatabaseService() as database:
        database.create_table(
            "sales",
            dataframe
        )

        analytics = AnalyticsService(database)

        summary = analytics.get_sales_summary()

        assert summary["total_revenue"] == 33820
        assert summary["total_profit"] == 9000
        assert summary["total_orders"] == 20
        assert summary["total_units_sold"] == 77
        assert summary["average_order_value"] == 1691
        assert summary["profit_margin"] == 26.61
