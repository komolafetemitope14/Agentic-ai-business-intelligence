from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from backend.app.main import app

from backend.app.schemas.agent_planning import (
    AgentPlanningResult,
    PlanningMetadata,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
)

from backend.app.services.agent.service import (
    AgentService,
)


SAMPLE_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "samples"
    / "sales.csv"
)

OBJECTIVE = (
    "Analyze overall business performance "
    "and regional revenue."
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def dataset_id(client):
    with SAMPLE_FILE.open("rb") as file:
        response = client.post(
            "/api/v1/datasets/upload",
            files={
                "file": (
                    "sales.csv",
                    file,
                    "text/csv",
                )
            },
        )

    assert response.status_code in (200, 201)

    return response.json()["dataset_id"]


def build_payload(**overrides):
    return {
        "objective": OBJECTIVE,
        "allow_external_ai": True,
        "allow_ai_analysis": False,
        "use_knowledge": False,
        "execution_mode": "local",
        **overrides,
    }


def mock_plan(self, request, registry):
    return AgentPlanningResult(
        status="ready",
        message="Plan ready.",
        plan=AgentPlan(
            objective=request.objective,
            steps=(
                AgentStep(
                    tool_name="get_business_metrics",
                    arguments={},
                ),
                AgentStep(
                    tool_name="get_regional_revenue",
                    arguments={},
                ),
            ),
        ),
        metadata=PlanningMetadata(
            provider="test",
            model="test-model",
            input_tokens=100,
            output_tokens=50,
            total_tokens=150,
            prompt_version="1.0.0",
            prompt_characters=500,
            latency_ms=1.0,
        ),
    )


def test_agent_endpoint_registered(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert (
        "/api/v1/datasets/{dataset_id}/agent"
        in response.json()["paths"]
    )


def test_external_ai_consent_required(
    client,
    monkeypatch,
):
    analyze = AsyncMock()

    monkeypatch.setattr(
        AgentService,
        "analyze",
        analyze,
    )

    response = client.post(
        f"/api/v1/datasets/{uuid4()}/agent",
        json=build_payload(
            allow_external_ai=False,
        ),
    )

    assert response.status_code == 403

    assert (
        response.json()["detail"]["code"]
        == "external_ai_disabled"
    )

    analyze.assert_not_called()


def test_missing_dataset(client):
    response = client.post(
        f"/api/v1/datasets/{uuid4()}/agent",
        json=build_payload(),
    )

    assert response.status_code == 404


def test_invalid_dataset_identifier(client):
    response = client.post(
        "/api/v1/datasets/invalid-id/agent",
        json=build_payload(),
    )

    assert response.status_code == 422


def test_invalid_execution_mode(
    client,
    dataset_id,
):
    response = client.post(
        f"/api/v1/datasets/{dataset_id}/agent",
        json=build_payload(
            execution_mode="unrestricted",
        ),
    )

    assert response.status_code == 422


def test_unexpected_request_fields(
    client,
    dataset_id,
):
    response = client.post(
        f"/api/v1/datasets/{dataset_id}/agent",
        json=build_payload(
            arbitrary_tool="delete_dataset",
        ),
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "execution_mode",
    ["local", "mcp"],
)
def test_agent_execution(
    client,
    dataset_id,
    monkeypatch,
    execution_mode,
):
    monkeypatch.setattr(
        AgentService,
        "_plan",
        mock_plan,
    )

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/agent",
        json=build_payload(
            execution_mode=execution_mode,
        ),
    )

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["dataset_id"] == dataset_id
    assert result["status"] == "success"

    assert (
        result["execution_mode"]
        == execution_mode
    )

    assert result["workflow"]["successful_steps"] == 2

    assert result["report"]["status"] == "complete"

    assert len(result["report"]["findings"]) == 2

    metrics = (
        result["workflow"]["results"][0]
        ["data"]["metrics"]
    )

    assert metrics["total_revenue"] == 33820

    assert metrics["total_profit"] == 9000


def test_agent_error_sanitization(
    client,
    dataset_id,
    monkeypatch,
):
    monkeypatch.setattr(
        AgentService,
        "analyze",
        AsyncMock(
            side_effect=RuntimeError(
                "internal-private-configuration"
            )
        ),
    )

    response = client.post(
        f"/api/v1/datasets/{dataset_id}/agent",
        json=build_payload(),
    )

    assert response.status_code == 500

    assert (
        response.json()["detail"]["code"]
        == "agent_execution_error"
    )

    assert (
        "internal-private-configuration"
        not in response.text
    )
