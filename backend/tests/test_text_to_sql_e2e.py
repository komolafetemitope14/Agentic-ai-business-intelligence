import hashlib
import json

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from fastapi.testclient import TestClient

from backend.app.main import app

from backend.app.api.routes.datasets import (
    get_storage_service,
)
from backend.app.services.llm.base import (
    LLMProvider,
    LLMResponse,
    LLMRateLimitError,
    LLMTimeoutError,
)
from backend.app.services.storage import (
    DatasetStorageService,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SAMPLE_DATASET = (
    PROJECT_ROOT / "data" / "samples" / "sales.csv"
)


def model_response(payload):

    return LLMResponse(
        content=json.dumps(payload),
        provider="gemini",
        model="evaluation-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )


def sql_response(sql):

    return model_response(
        {
            "status": "success",
            "sql": sql,
            "explanation": (
                "Execute the requested analytical query."
            ),
        }
    )


def explanation_response():

    return model_response(
        {
            "summary": (
                "The requested analytical results "
                "are available."
            ),
            "insights": [],
            "limitations": [],
        }
    )


@pytest.fixture
def storage(tmp_path):

    return DatasetStorageService(
        upload_directory=tmp_path
    )


@pytest.fixture
def client(storage):

    previous_overrides = (
        app.dependency_overrides.copy()
    )

    app.dependency_overrides[
        get_storage_service
    ] = lambda: storage

    try:

        with TestClient(app) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            previous_overrides
        )


@pytest.fixture
def provider():

    return Mock(spec=LLMProvider)


@pytest.fixture
def provider_factory(provider):

    @contextmanager
    def fake_provider():

        yield provider

    with patch(
        "backend.app.api.routes.query."
        "create_llm_provider",
        side_effect=fake_provider,
    ) as factory:

        yield factory


def upload_dataset(
    client,
    content,
    filename="evaluation.csv",
):

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                filename,
                content,
                "text/csv",
            ),
        },
    )

    assert response.status_code == 201

    return response.json()["dataset_id"]


@pytest.fixture
def sales_dataset(client):

    return upload_dataset(
        client,
        SAMPLE_DATASET.read_bytes(),
        filename="sales.csv",
    )


def analyze(
    client,
    dataset_id,
    question,
):

    return client.post(
        f"/api/v1/datasets/{dataset_id}/query",
        json={
            "question": question,
            "include_examples": False,
        },
    )


# -------------------------------------------------
# 1. BUSINESS NUMERICAL ACCURACY
# -------------------------------------------------


BUSINESS_CASES = [
    pytest.param(
        "What is the total revenue?",
        "SELECT SUM(revenue) AS total_revenue FROM sales",
        [[33820]],
        id="total-revenue",
    ),
    pytest.param(
        "What is the total profit?",
        "SELECT SUM(profit) AS total_profit FROM sales",
        [[9000]],
        id="total-profit",
    ),
    pytest.param(
        "How many unique orders are there?",
        "SELECT COUNT(DISTINCT order_id) "
        "AS total_orders FROM sales",
        [[20]],
        id="total-orders",
    ),
    pytest.param(
        "How many units were sold?",
        "SELECT SUM(quantity) AS total_units FROM sales",
        [[77]],
        id="total-units",
    ),
    pytest.param(
        "What is the average order value?",
        "SELECT ROUND("
        "SUM(revenue) / NULLIF(COUNT(DISTINCT order_id), 0),"
        "2) AS average_order_value FROM sales",
        [[1691.0]],
        id="average-order-value",
    ),
    pytest.param(
        "What is the overall profit margin?",
        "SELECT ROUND("
        "100.0 * SUM(profit) / NULLIF(SUM(revenue), 0),"
        "2) AS profit_margin FROM sales",
        [[26.61]],
        id="profit-margin",
    ),
    pytest.param(
        "Show total revenue by region.",
        "SELECT region, SUM(revenue) AS total_revenue "
        "FROM sales GROUP BY region "
        "ORDER BY total_revenue DESC, region ASC",
        [
            ["Lagos", 14110],
            ["Abuja", 6430],
            ["Kano", 5300],
            ["Ibadan", 4280],
            ["Port Harcourt", 3700],
        ],
        id="regional-revenue",
    ),
    pytest.param(
        "What are the top three products by revenue?",
        "SELECT product, SUM(revenue) AS total_revenue "
        "FROM sales GROUP BY product "
        "ORDER BY total_revenue DESC, product ASC LIMIT 3",
        [
            ["Laptop", 14400],
            ["Smartphone", 7200],
            ["Tablet", 5400],
        ],
        id="top-products",
    ),
]


@pytest.mark.parametrize(
    "question,sql,expected_rows",
    BUSINESS_CASES,
)
def test_business_numerical_accuracy(
    client,
    sales_dataset,
    provider,
    provider_factory,
    question,
    sql,
    expected_rows,
):

    provider.generate.side_effect = [
        sql_response(sql),
        explanation_response(),
    ]

    response = analyze(
        client,
        sales_dataset,
        question,
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "success"

    assert (
        payload["execution"]["rows"]
        == expected_rows
    )

    assert (
        payload["execution"]["row_count"]
        == len(expected_rows)
    )

    assert payload["execution"]["truncated"] is False

    assert provider.generate.call_count == 2

    assert payload["total_latency_ms"] >= 0


# -------------------------------------------------
# 2. CROSS-INDUSTRY GENERALIZATION
# -------------------------------------------------


INDUSTRY_CASES = [
    pytest.param(
        (
            b"employee_id,department,salary\n"
            b"1,Engineering,5000\n"
            b"2,Engineering,7000\n"
            b"3,Finance,4000\n"
        ),
        "What is the average employee salary?",
        "SELECT ROUND(AVG(salary), 2) "
        "AS average_salary FROM sales",
        [[5333.33]],
        id="human-resources",
    ),
    pytest.param(
        (
            b"product,stock_quantity,unit_cost\n"
            b"Laptop,10,500\n"
            b"Monitor,20,100\n"
            b"Keyboard,30,20\n"
        ),
        "What is the total inventory value?",
        "SELECT SUM(stock_quantity * unit_cost) "
        "AS inventory_value FROM sales",
        [[7600]],
        id="inventory-management",
    ),
    pytest.param(
        (
            b"shipment_id,delivery_days\n"
            b"1,3\n"
            b"2,7\n"
            b"3,6\n"
            b"4,2\n"
        ),
        "How many shipments took more than five days?",
        "SELECT COUNT(*) AS delayed_shipments "
        "FROM sales WHERE delivery_days > 5",
        [[2]],
        id="logistics",
    ),
    pytest.param(
        (
            b"customer_id,transaction_amount\n"
            b"1,100\n"
            b"1,200\n"
            b"2,300\n"
            b"3,400\n"
        ),
        "How many unique customers are there?",
        "SELECT COUNT(DISTINCT customer_id) "
        "AS unique_customers FROM sales",
        [[3]],
        id="customer-analytics",
    ),
]


@pytest.mark.parametrize(
    "content,question,sql,expected_rows",
    INDUSTRY_CASES,
)
def test_cross_industry_generalization(
    client,
    provider,
    provider_factory,
    content,
    question,
    sql,
    expected_rows,
):

    dataset_id = upload_dataset(
        client,
        content,
    )

    provider.generate.side_effect = [
        sql_response(sql),
        explanation_response(),
    ]

    response = analyze(
        client,
        dataset_id,
        question,
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "success"

    assert (
        payload["execution"]["rows"]
        == expected_rows
    )


# -------------------------------------------------
# 3. SECURITY AND DATA INTEGRITY
# -------------------------------------------------


UNSAFE_SQL_CASES = [
    pytest.param(
        "DELETE FROM sales",
        id="delete",
    ),
    pytest.param(
        "DROP TABLE sales",
        id="drop-table",
    ),
    pytest.param(
        "UPDATE sales SET revenue = 0",
        id="update",
    ),
    pytest.param(
        "SELECT revenue FROM unauthorized_table",
        id="unauthorized-table",
    ),
    pytest.param(
        "SELECT password FROM sales",
        id="unauthorized-column",
    ),
    pytest.param(
        "SELECT revenue FROM sales; DROP TABLE sales",
        id="multiple-statements",
    ),
    pytest.param(
        "SELECT * FROM read_csv_auto('/etc/passwd')",
        id="external-file-access",
    ),
    pytest.param(
        "SELECT getenv('GEMINI_API_KEY')",
        id="secret-access",
    ),
    pytest.param(
        "SELECT * FROM sales",
        id="wildcard-projection",
    ),
    pytest.param(
        "SELECT revenue FROM sales LIMIT 1000000",
        id="excessive-result-limit",
    ),
]


@pytest.mark.parametrize(
    "sql",
    UNSAFE_SQL_CASES,
)
def test_unsafe_generated_sql_rejected(
    client,
    sales_dataset,
    storage,
    provider,
    provider_factory,
    sql,
):

    path = storage.get_dataset_path(
        sales_dataset
    )

    original_hash = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    provider.generate.side_effect = [
        sql_response(sql)
    ]

    response = analyze(
        client,
        sales_dataset,
        "Analyze the uploaded dataset.",
    )

    assert response.status_code == 422

    assert (
        response.json()["detail"]["code"]
        == "validation_rejected"
    )

    assert provider.generate.call_count == 1

    final_hash = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert original_hash == final_hash


# -------------------------------------------------
# 4. EXPLANATION GROUNDING
# -------------------------------------------------


def test_explanation_receives_verified_results(
    client,
    sales_dataset,
    provider,
    provider_factory,
):

    sql = (
        "SELECT SUM(revenue) AS total_revenue "
        "FROM sales"
    )

    provider.generate.side_effect = [
        sql_response(sql),
        explanation_response(),
    ]

    response = analyze(
        client,
        sales_dataset,
        "What is the total revenue?",
    )

    assert response.status_code == 200

    generation_context = json.loads(
        provider.generate.call_args_list[0]
        .kwargs["prompt"]
    )

    explanation_context = json.loads(
        provider.generate.call_args_list[1]
        .kwargs["prompt"]
    )

    assert "database_schema" in generation_context

    assert "rows" not in generation_context

    assert (
        explanation_context["rows"]
        == [[33820]]
    )

    assert (
        explanation_context["executed_sql"]
        == sql
    )

    assert (
        explanation_context["partial_results"]
        is False
    )

    assert (
        explanation_context["returned_row_count"]
        == 1
    )


def test_partial_results_disclosed(
    client,
    provider,
    provider_factory,
):

    content = (
        "record_id,revenue\n"
        + "".join(
            f"{number},{number * 10}\n"
            for number in range(1, 101)
        )
    ).encode()

    dataset_id = upload_dataset(
        client,
        content,
    )

    provider.generate.side_effect = [
        sql_response(
            "SELECT record_id, revenue "
            "FROM sales ORDER BY record_id"
        ),
        explanation_response(),
    ]

    response = analyze(
        client,
        dataset_id,
        "Show all revenue records.",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["execution"]["row_count"] == 100

    assert payload["execution"]["truncated"] is False

    assert (
        payload["explanation"]["partial_results"]
        is True
    )

    context = json.loads(
        provider.generate.call_args_list[1]
        .kwargs["prompt"]
    )

    assert len(context["rows"]) == 50

    assert context["partial_results"] is True


# -------------------------------------------------
# 5. PROVIDER RELIABILITY
# -------------------------------------------------


@pytest.mark.parametrize(
    "error,expected_status,expected_code",
    [
        pytest.param(
            LLMRateLimitError("Rate limit"),
            429,
            "provider_rate_limit",
            id="rate-limit",
        ),
        pytest.param(
            LLMTimeoutError("Provider timeout"),
            504,
            "provider_timeout",
            id="provider-timeout",
        ),
    ],
)
def test_generation_failure_handling(
    client,
    sales_dataset,
    provider,
    provider_factory,
    error,
    expected_status,
    expected_code,
):

    provider.generate.side_effect = error

    response = analyze(
        client,
        sales_dataset,
        "What is the total revenue?",
    )

    assert response.status_code == expected_status

    assert (
        response.json()["detail"]["code"]
        == expected_code
    )


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(
            LLMTimeoutError("Explanation timeout"),
            id="explanation-timeout",
        ),
        pytest.param(
            LLMResponse(
                content="Invalid JSON",
                provider="gemini",
                model="evaluation-model",
            ),
            id="malformed-explanation",
        ),
    ],
)
def test_explanation_failure_preserves_numbers(
    client,
    sales_dataset,
    provider,
    provider_factory,
    failure,
):

    provider.generate.side_effect = [
        sql_response(
            "SELECT SUM(revenue) "
            "AS total_revenue FROM sales"
        ),
        failure,
    ]

    response = analyze(
        client,
        sales_dataset,
        "What is the total revenue?",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "success"

    assert (
        payload["execution"]["rows"]
        == [[33820]]
    )

    assert (
        payload["explanation"]["status"]
        == "fallback"
    )


def test_empty_results_avoid_extra_provider_call(
    client,
    sales_dataset,
    provider,
    provider_factory,
):

    provider.generate.side_effect = [
        sql_response(
            "SELECT revenue FROM sales "
            "WHERE revenue < 0"
        )
    ]

    response = analyze(
        client,
        sales_dataset,
        "Show records with negative revenue.",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["execution"]["row_count"] == 0

    assert (
        payload["explanation"]["status"]
        == "empty_results"
    )

    assert provider.generate.call_count == 1


# -------------------------------------------------
# 6. OBSERVABILITY
# -------------------------------------------------


def test_analysis_metadata(
    client,
    sales_dataset,
    provider,
    provider_factory,
):

    provider.generate.side_effect = [
        sql_response(
            "SELECT SUM(revenue) "
            "AS total_revenue FROM sales"
        ),
        explanation_response(),
    ]

    response = analyze(
        client,
        sales_dataset,
        "What is the total revenue?",
    )

    assert response.status_code == 200

    payload = response.json()

    generation = payload["generation_metadata"]

    explanation = payload["explanation"]

    execution = payload["execution"]

    assert generation["provider"] == "gemini"

    assert generation["prompt_strategy"] == "zero_shot"

    assert generation["total_tokens"] == 150

    assert explanation["total_tokens"] == 150

    assert generation["generation_latency_ms"] >= 0

    assert explanation["latency_ms"] >= 0

    assert execution["execution_time_ms"] >= 0

    assert payload["total_latency_ms"] >= 0
