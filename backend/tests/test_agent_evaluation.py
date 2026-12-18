import asyncio

from types import SimpleNamespace

from unittest.mock import Mock

import pandas as pd
import pytest

from backend.evaluation.benchmark import (
    load_benchmark,
)

from backend.evaluation.agent_evaluator import (
    AgentEvaluator,
    reference_plan,
    report_evidence_is_valid,
    score_plan,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
)


@pytest.fixture(scope="module")
def benchmark():

    return load_benchmark()


@pytest.fixture(scope="module")
def dataframe(benchmark):

    return pd.read_csv(
        benchmark.dataset_path
    )


@pytest.fixture
def agent_case(benchmark):

    return benchmark.agent_cases[0]


def test_correct_plan(agent_case):

    planning = reference_plan(
        agent_case,
        None,
    )

    assert planning.plan is not None

    score = score_plan(
        agent_case,
        planning.plan,
    )

    assert score.correct

    assert score.required_tool_recall == 1.0

    assert not score.disallowed_tools


def test_missing_required_tool(agent_case):

    plan = AgentPlan(
        objective=agent_case.objective,
        steps=(
            AgentStep(
                tool_name="get_business_metrics",
            ),
        ),
    )

    score = score_plan(
        agent_case,
        plan,
    )

    assert not score.correct

    assert score.required_tool_recall == pytest.approx(
        1 / 3
    )

    assert "get_regional_revenue" in score.missing_tools


def test_disallowed_tool(benchmark):

    case = benchmark.agent_cases[1]

    plan = AgentPlan(
        objective=case.objective,
        steps=(
            AgentStep(
                tool_name="inspect_dataset_schema"
            ),
            AgentStep(
                tool_name="get_business_metrics"
            ),
            AgentStep(
                tool_name="get_product_revenue"
            ),
        ),
    )

    score = score_plan(
        case,
        plan,
    )

    assert not score.correct

    assert score.disallowed_tools == (
        "get_product_revenue",
    )


def test_invalid_report_evidence():

    workflow = SimpleNamespace(
        results=[
            SimpleNamespace(
                status="success",
                tool_name="get_business_metrics",
            )
        ]
    )

    report = SimpleNamespace(
        findings=[
            SimpleNamespace(
                source_step=2,
                tool_name="get_business_metrics",
            )
        ],
        recommendations=[],
    )

    assert not report_evidence_is_valid(
        workflow,
        report,
    )


def test_report_evidence_tool_mismatch():

    workflow = SimpleNamespace(
        results=[
            SimpleNamespace(
                status="success",
                tool_name="get_business_metrics",
            )
        ]
    )

    report = SimpleNamespace(
        findings=[
            SimpleNamespace(
                source_step=1,
                tool_name="get_product_revenue",
            )
        ],
        recommendations=[],
    )

    assert not report_evidence_is_valid(
        workflow,
        report,
    )


def test_invalid_metrics_rejected(
    benchmark,
    dataframe,
):

    evaluator = AgentEvaluator(
        benchmark,
        dataframe,
    )

    result = SimpleNamespace(
        status="success",
        tool_name="get_business_metrics",
        data={
            "metrics": {
                "total_revenue": 999999
            }
        },
    )

    assert not evaluator.verify_tool_result(
        result
    )


def test_invalid_plan_not_executed(
    benchmark,
    dataframe,
    agent_case,
):

    def incorrect_planner(case, registry):

        planning = reference_plan(
            case,
            registry,
        )

        return planning.model_copy(
            update={
                "plan": AgentPlan(
                    objective=case.objective,
                    steps=(
                        AgentStep(
                            tool_name="get_business_metrics"
                        ),
                    ),
                )
            }
        )

    evaluator = AgentEvaluator(
        benchmark,
        dataframe,
        plan_generator=incorrect_planner,
    )

    result = asyncio.run(
        evaluator.evaluate(
            agent_case,
            "local",
        )
    )

    assert result.status == "incorrect_plan"

    assert result.workflow_assessment is None


def test_planning_error_sanitized(
    benchmark,
    dataframe,
    agent_case,
):

    planner = Mock(
        side_effect=RuntimeError(
            "private-provider-information"
        )
    )

    evaluator = AgentEvaluator(
        benchmark,
        dataframe,
        plan_generator=planner,
    )

    result = asyncio.run(
        evaluator.evaluate(
            agent_case,
            "local",
        )
    )

    assert result.status == "planning_error"

    assert (
        "private-provider-information"
        not in result.reason
    )


@pytest.mark.parametrize(
    "mode",
    ["local", "mcp"],
)
@pytest.mark.parametrize(
    "case_index",
    [0, 1, 2],
)
def test_reference_agent_workflows(
    benchmark,
    dataframe,
    mode,
    case_index,
):

    evaluator = AgentEvaluator(
        benchmark,
        dataframe,
    )

    result = asyncio.run(
        evaluator.evaluate(
            benchmark.agent_cases[case_index],
            mode,
        )
    )

    assert result.status == "passed", result

    assert result.plan_assessment is not None

    assert result.plan_assessment.correct

    assert result.workflow_assessment is not None

    workflow = result.workflow_assessment

    assert workflow.execution_success

    assert workflow.tool_results_correct

    assert workflow.evidence_valid

    assert workflow.report_complete

    assert result.total_tokens is None
