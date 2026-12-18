import json

from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)

from backend.app.services.agent.planner import (
    AgentPlanner,
    AgentPlanningError,
)

from backend.app.services.agent.workflow import (
    AgentWorkflow,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]


OBJECTIVE = (
    "Analyze overall business performance "
    "and regional revenue."
)


@pytest.fixture
def registry():

    dataframe = pd.read_csv(
        PROJECT_ROOT
        / "data"
        / "samples"
        / "sales.csv"
    )

    return build_agent_registry(
        dataset_id="test-dataset",
        dataframe=dataframe,
    )


@pytest.fixture
def provider():

    return Mock()


def configure_response(
    provider,
    steps,
    status="ready",
):

    provider.generate.return_value = Mock(
        content=json.dumps(
            {
                "status": status,
                "message": "Planning completed.",
                "steps": steps,
            }
        ),
        provider="gemini",
        model="test-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )


def step(
    tool_name,
    arguments=None,
):

    return {
        "tool_name": tool_name,
        "arguments": (
            arguments
            if arguments is not None
            else {}
        ),
    }


def test_generate_and_execute_plan(
    registry,
    provider,
):

    configure_response(
        provider,
        [
            step("get_business_metrics"),
            step("get_regional_revenue"),
        ],
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    planning = planner.plan(
        OBJECTIVE
    )

    assert planning.status == "ready"

    assert planning.plan is not None

    assert len(planning.plan.steps) == 2

    result = AgentWorkflow(
        registry
    ).run(
        planning.plan
    )

    assert result.status == "success"

    assert result.successful_steps == 2

    assert (
        result.results[0].data["metrics"]["total_revenue"]
        == 33820
    )

    provider.generate.assert_called_once()


def test_external_ai_permission(
    registry,
    provider,
):

    planner = AgentPlanner(
        provider,
        registry,
    )

    with pytest.raises(AgentPlanningError) as error:

        planner.plan(OBJECTIVE)

    assert error.value.code == "external_ai_disabled"

    provider.generate.assert_not_called()


def test_available_tools_filtered(
    registry,
    provider,
):

    configure_response(
        provider,
        [step("get_business_metrics")],
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
        allow_knowledge=False,
        allow_ai_analysis=False,
    )

    planner.plan(OBJECTIVE)

    call = provider.generate.call_args

    payload = json.loads(
        call.kwargs["prompt"]
    )

    names = {
        tool["name"]
        for tool in payload["available_tools"]
    }

    assert "analyze_dataset" not in names

    assert (
        "retrieve_business_knowledge"
        not in names
    )

    assert "get_business_metrics" in names


@pytest.mark.parametrize(
    "status",
    [
        "clarification_required",
        "unsupported",
    ],
)
def test_incomplete_plan(
    registry,
    provider,
    status,
):

    configure_response(
        provider,
        [],
        status=status,
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    result = planner.plan(
        OBJECTIVE
    )

    assert result.status == status

    assert result.plan is None


@pytest.mark.parametrize(
    "steps",
    [
        [step("unknown_tool")],
        [
            step(
                "get_business_metrics",
                {"dataset_id": "another-dataset"},
            )
        ],
        [
            step(
                "retrieve_business_knowledge",
                {"question": "What is the policy?"},
            )
        ],
        [
            step(
                "analyze_dataset",
                {
                    "question": "What is revenue?",
                    "use_knowledge": True,
                },
            )
        ],
        [
            step("get_business_metrics"),
            step("get_business_metrics"),
        ],
        [],
    ],
)
def test_invalid_plan_rejected(
    registry,
    provider,
    steps,
):

    configure_response(
        provider,
        steps,
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    with pytest.raises(AgentPlanningError) as error:

        planner.plan(
            OBJECTIVE
        )

    assert error.value.code == "invalid_plan"


def test_ai_step_budget(
    registry,
    provider,
):

    configure_response(
        provider,
        [
            step(
                "analyze_dataset",
                {"question": question},
            )
            for question in (
                "What is revenue?",
                "What is total profit?",
                "What is the average order value?",
            )
        ],
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    with pytest.raises(AgentPlanningError) as error:

        planner.plan(
            OBJECTIVE
        )

    assert error.value.code == "invalid_plan"


def test_malformed_json(
    registry,
    provider,
):

    provider.generate.return_value = Mock(
        content="This is not JSON."
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    with pytest.raises(AgentPlanningError) as error:

        planner.plan(
            OBJECTIVE
        )

    assert error.value.code == "invalid_plan"


def test_duplicate_json_keys(
    registry,
    provider,
):

    provider.generate.return_value = Mock(
        content=(
            '{"status":"ready",'
            '"status":"unsupported",'
            '"message":"Invalid",'
            '"steps":[]}'
        )
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    with pytest.raises(AgentPlanningError) as error:

        planner.plan(
            OBJECTIVE
        )

    assert error.value.code == "invalid_plan"


def test_provider_failure(
    registry,
    provider,
):

    provider.generate.side_effect = RuntimeError(
        "Sensitive provider implementation details"
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    with pytest.raises(AgentPlanningError) as error:

        planner.plan(
            OBJECTIVE
        )

    assert error.value.code == "provider_error"

    assert "Sensitive" not in str(error.value)


def test_planning_metadata(
    registry,
    provider,
):

    configure_response(
        provider,
        [step("get_business_metrics")],
    )

    planner = AgentPlanner(
        provider,
        registry,
        allow_external_ai=True,
    )

    result = planner.plan(
        OBJECTIVE
    )

    call = provider.generate.call_args

    expected_characters = (
        len(call.kwargs["prompt"])
        + len(call.kwargs["system_prompt"])
    )

    assert (
        result.metadata.prompt_characters
        == expected_characters
    )

    assert result.metadata.total_tokens == 150

    assert result.metadata.latency_ms >= 0
