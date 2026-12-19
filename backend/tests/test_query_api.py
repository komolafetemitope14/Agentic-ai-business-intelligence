import json

from contextlib import contextmanager
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from backend.app.main import app

from backend.app.api.routes.datasets import (
    get_storage_service,
)
from backend.app.services.llm.base import (
    LLMProvider,
    LLMResponse,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from backend.app.services.storage import (
    DatasetStorageService,
)


def response(payload):

    return LLMResponse(
        content=json.dumps(payload),
        provider="gemini",
        model="test-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )


def sql_response(
    sql="SELECT SUM(revenue) AS total FROM sales",
):

    return response(
        {
            "status": "success",
            "sql": sql,
            "explanation": "Calculate total revenue.",
        }
    )


def explanation_response():

    return response(
        {
            "summary": "Total revenue is 2150.",
            "insights": [],
            "limitations": [],
        }
    )


@pytest.fixture
def client(tmp_path):

    storage = DatasetStorageService(
        upload_directory=tmp_path
    )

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
def dataset_id(client):

    content = (
        "product,revenue,region\n"
        "Laptop,1200,Lagos\n"
        "Monitor,350,Abuja\n"
        "Tablet,600,Lagos\n"
    )

    result = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "sales.csv",
                content.encode(),
                "text/csv",
            )
        },
    )

    assert result.status_code == 201

    return result.json()["dataset_id"]


@pytest.fixture
def provider():

    mock = Mock(spec=LLMProvider)

    mock.generate.side_effect = [
        sql_response(),
        explanation_response(),
    ]

    return mock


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


def query(
    client,
    dataset_id,
    question="What is the total revenue?",
    **kwargs,
):

    return client.post(
        f"/api/v1/datasets/{dataset_id}/query",
        json={
            "question": question,
            **kwargs,
        },
    )


def test_successful_query(
    client,
    dataset_id,
    provider,
    provider_factory,
):

    result = query(client, dataset_id)

    assert result.status_code == 200

    payload = result.json()

    assert payload["dataset_id"] == dataset_id
    assert payload["status"] == "success"

    assert (
        payload["execution"]["rows"]
        == [[2150]]
    )

    assert (
        payload["explanation"]["status"]
        == "success"
    )

    assert provider.generate.call_count == 2


def test_missing_dataset(
    client,
    provider_factory,
):

    result = query(
        client,
        str(uuid4()),
    )

    assert result.status_code == 404

    provider_factory.assert_not_called()


def test_invalid_dataset_identifier(
    client,
    provider_factory,
):

    result = query(
        client,
        "not-a-uuid",
    )

    assert result.status_code == 422

    provider_factory.assert_not_called()


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        None,
        123,
        "x" * 2001,
    ],
)
def test_invalid_question(
    client,
    dataset_id,
    provider_factory,
    question,
):

    result = query(
        client,
        dataset_id,
        question=question,
    )

    assert result.status_code == 422

    provider_factory.assert_not_called()


def test_unknown_request_field(
    client,
    dataset_id,
    provider_factory,
):

    result = query(
        client,
        dataset_id,
        sql="DELETE FROM sales",
    )

    assert result.status_code == 422

    provider_factory.assert_not_called()


def test_invalid_examples_flag(
    client,
    dataset_id,
    provider_factory,
):

    result = query(
        client,
        dataset_id,
        include_examples="true",
    )

    assert result.status_code == 422

    provider_factory.assert_not_called()


@pytest.mark.parametrize(
    "status",
    [
        "unsupported",
        "clarification_required",
    ],
)
def test_non_execution_response(
    client,
    dataset_id,
    provider,
    provider_factory,
    status,
):

    provider.generate.side_effect = [
        response(
            {
                "status": status,
                "sql": None,
                "explanation": (
                    "Additional information is required."
                ),
            }
        )
    ]

    result = query(client, dataset_id)

    assert result.status_code == 200

    payload = result.json()

    assert payload["status"] == status
    assert payload["execution"] is None
    assert payload["sql"] is None

    assert provider.generate.call_count == 1


def test_destructive_sql_blocked(
    client,
    dataset_id,
    provider,
    provider_factory,
):

    provider.generate.side_effect = [
        sql_response("DELETE FROM sales")
    ]

    result = query(client, dataset_id)

    assert result.status_code == 422

    assert (
        result.json()["detail"]["code"]
        == "validation_rejected"
    )

    assert provider.generate.call_count == 1


def test_provider_rate_limit(
    client,
    dataset_id,
    provider,
    provider_factory,
):

    provider.generate.side_effect = (
        LLMRateLimitError("Sensitive provider error")
    )

    result = query(client, dataset_id)

    assert result.status_code == 429

    assert (
        result.json()["detail"]["code"]
        == "provider_rate_limit"
    )

    assert "Sensitive provider error" not in (
        result.text
    )


def test_provider_timeout(
    client,
    dataset_id,
    provider,
    provider_factory,
):

    provider.generate.side_effect = (
        LLMTimeoutError("Provider timeout")
    )

    result = query(client, dataset_id)

    assert result.status_code == 504

    assert (
        result.json()["detail"]["code"]
        == "provider_timeout"
    )


def test_provider_configuration_failure(
    client,
    dataset_id,
):

    with patch(
        "backend.app.api.routes.query."
        "create_llm_provider",
        side_effect=LLMConfigurationError(
            "Sensitive configuration"
        ),
    ):

        result = query(client, dataset_id)

    assert result.status_code == 503

    assert "Sensitive configuration" not in (
        result.text
    )


def test_malformed_generation_response(
    client,
    dataset_id,
    provider,
    provider_factory,
):

    provider.generate.side_effect = [
        LLMResponse(
            content="not JSON",
            provider="gemini",
            model="test-model",
        )
    ]

    result = query(client, dataset_id)

    assert result.status_code == 502

    assert (
        result.json()["detail"]["code"]
        == "invalid_generated_response"
    )


def test_explanation_fallback(
    client,
    dataset_id,
    provider,
    provider_factory,
):

    provider.generate.side_effect = [
        sql_response(),
        LLMTimeoutError("Provider timeout"),
    ]

    result = query(client, dataset_id)

    assert result.status_code == 200

    payload = result.json()

    assert payload["status"] == "success"

    assert (
        payload["execution"]["rows"]
        == [[2150]]
    )

    assert (
        payload["explanation"]["status"]
        == "fallback"
    )


def test_few_shot_request(
    client,
    dataset_id,
    provider_factory,
):

    result = query(
        client,
        dataset_id,
        include_examples=True,
    )

    assert result.status_code == 200

    metadata = (
        result.json()["generation_metadata"]
    )

    assert (
        metadata["prompt_strategy"]
        == "few_shot"
    )


def test_openapi_registration(client):

    result = client.get("/openapi.json")

    assert result.status_code == 200

    paths = result.json()["paths"]

    assert (
        "/api/v1/datasets/{dataset_id}/query"
        in paths
    )

    assert "post" in paths[
        "/api/v1/datasets/{dataset_id}/query"
    ]


def test_existing_health_endpoint(client):

    result = client.get("/health")

    assert result.status_code == 200

    assert result.json() == {
        "status": "healthy"
    }


def test_dataset_unchanged_after_analysis(
    client,
    dataset_id,
    provider_factory,
):

    before = client.get(
        f"/api/v1/datasets/{dataset_id}/preview"
    )

    analysis = query(client, dataset_id)

    after = client.get(
        f"/api/v1/datasets/{dataset_id}/preview"
    )

    assert analysis.status_code == 200

    assert before.status_code == 200
    assert after.status_code == 200

    assert before.json() == after.json()
