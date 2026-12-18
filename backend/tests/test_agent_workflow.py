from pathlib import Path

import pandas as pd
import pytest

from pydantic import ValidationError

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
)

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)

from backend.app.services.agent.workflow import (
    AgentWorkflow,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]


@pytest.fixture
def dataframe():

    return pd.read_csv(
        PROJECT_ROOT
        / "data"
        / "samples"
        / "sales.csv"
    )


@pytest.fixture
def registry(dataframe):

    return build_agent_registry(
        dataset_id="test-dataset",
        dataframe=dataframe,
    )


@pytest.fixture
def workflow(registry):

    return AgentWorkflow(
        registry
    )


def test_combined_registry(registry):

    assert len(
        registry.list_tools()
    ) == 6


def test_business_metrics_tool(registry):

    result = registry.execute(
        "get_business_metrics",
        {},
    )

    assert result.status == "success"

    metrics = result.data["metrics"]

    assert metrics["total_revenue"] == 33820

    assert metrics["total_profit"] == 9000

    assert metrics["total_orders"] == 20

    assert metrics["profit_margin"] == 26.61


def test_regional_revenue_tool(registry):

    result = registry.execute(
        "get_regional_revenue",
        {},
    )

    assert result.status == "success"

    regions = result.data[
        "revenue_by_region"
    ]

    assert regions[0]["region"] == "Lagos"

    assert (
        regions[0]["total_revenue"]
        == 14110
    )

    assert len(regions) == 5


def test_product_revenue_tool(registry):

    result = registry.execute(
        "get_product_revenue",
        {},
    )

    assert result.status == "success"

    products = result.data[
        "revenue_by_product"
    ]

    assert sum(
        product["total_revenue"]
        for product in products
    ) == 33820


def test_invalid_analytics_dataset():

    registry = build_agent_registry(
        dataset_id="invalid-dataset",
        dataframe=pd.DataFrame(
            {
                "region": ["Lagos"],
                "revenue": [100],
            }
        ),
    )

    result = registry.execute(
        "get_business_metrics",
        {},
    )

    assert result.status == "error"

    assert result.error_code == "invalid_dataset"


def test_complete_workflow(workflow):

    plan = AgentPlan(
        objective="Analyze business performance.",
        steps=(
            AgentStep(
                tool_name="inspect_dataset_schema"
            ),
            AgentStep(
                tool_name="get_business_metrics"
            ),
            AgentStep(
                tool_name="get_regional_revenue"
            ),
            AgentStep(
                tool_name="get_product_revenue"
            ),
        ),
    )

    result = workflow.run(
        plan
    )

    assert result.status == "success"

    assert result.planned_steps == 4

    assert result.executed_steps == 4

    assert result.successful_steps == 4

    assert result.latency_ms >= 0


def test_workflow_stops_after_failure(workflow):

    plan = AgentPlan(
        objective="Analyze business performance.",
        steps=(
            AgentStep(
                tool_name="get_business_metrics"
            ),
            AgentStep(
                tool_name="unknown_tool"
            ),
            AgentStep(
                tool_name="get_product_revenue"
            ),
        ),
    )

    result = workflow.run(
        plan
    )

    assert result.status == "partial"

    assert result.planned_steps == 3

    assert result.executed_steps == 2

    assert result.successful_steps == 1

    assert (
        result.results[1].error_code
        == "unknown_tool"
    )


def test_first_step_failure(workflow):

    plan = AgentPlan(
        objective="Analyze business performance.",
        steps=(
            AgentStep(
                tool_name="unknown_tool"
            ),
            AgentStep(
                tool_name="get_business_metrics"
            ),
        ),
    )

    result = workflow.run(
        plan
    )

    assert result.status == "error"

    assert result.executed_steps == 1

    assert result.successful_steps == 0


def test_workflow_state_isolated(workflow):

    plan = AgentPlan(
        objective="Calculate business metrics.",
        steps=(
            AgentStep(
                tool_name="get_business_metrics"
            ),
        ),
    )

    first = workflow.run(plan)

    second = workflow.run(plan)

    assert first.executed_steps == 1

    assert second.executed_steps == 1

    assert len(second.results) == 1


def test_empty_plan_rejected():

    with pytest.raises(ValidationError):

        AgentPlan(
            objective="Analyze sales.",
            steps=(),
        )


def test_plan_step_limit():

    with pytest.raises(ValidationError):

        AgentPlan(
            objective="Analyze sales.",
            steps=tuple(
                AgentStep(
                    tool_name="get_business_metrics"
                )
                for _ in range(9)
            ),
        )


def test_plan_ai_budget():

    with pytest.raises(ValidationError):

        AgentPlan(
            objective="Analyze sales.",
            steps=tuple(
                AgentStep(
                    tool_name="analyze_dataset",
                    arguments={
                        "question": (
                            "What is total revenue?"
                        ),
                    },
                )
                for _ in range(3)
            ),
        )
