import asyncio
import json

from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from backend.app.schemas.agent_analysis import (
    AgentAnalysisRequest,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
)

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)

from backend.app.services.agent.planner import (
    AgentPlanningError,
)

from backend.app.services.agent.report_builder import (
    AgentReportBuilder,
)

from backend.app.services.agent.service import (
    AgentService,
)

from backend.app.services.agent.workflow import (
    AgentWorkflow,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]


OBJECTIVE = (
    "Analyze business performance "
    "and revenue distribution."
)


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


def make_plan(*names):

    return AgentPlan(
        objective=OBJECTIVE,
        steps=tuple(
            AgentStep(
                tool_name=name
            )
            for name in names
        ),
    )


def make_provider(
    status="ready",
    steps=None,
):

    if steps is None:

        steps = [
            {
                "tool_name": "get_business_metrics",
                "arguments": {},
            },
            {
                "tool_name": "get_regional_revenue",
                "arguments": {},
            },
            {
                "tool_name": "get_product_revenue",
                "arguments": {},
            },
        ]

    provider = Mock()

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

    return provider


def test_complete_report(registry):

    workflow = AgentWorkflow(
        registry
    ).run(
        make_plan(
            "get_business_metrics",
            "get_regional_revenue",
            "get_product_revenue",
        )
    )

    report = AgentReportBuilder().build(
        workflow
    )

    assert report.status == "complete"

    assert len(report.findings) == 3

    assert "33,820" in report.executive_summary

    assert "9,000" in report.executive_summary

    assert "26.61%" in report.executive_summary


def test_report_evidence_references(registry):

    workflow = AgentWorkflow(
        registry
    ).run(
        make_plan(
            "get_business_metrics",
            "get_regional_revenue",
            "get_product_revenue",
        )
    )

    report = AgentReportBuilder().build(
        workflow
    )

    assert [
        finding.source_step
        for finding in report.findings
    ] == [1, 2, 3]

    assert "Lagos" in report.findings[1].detail

    assert "Laptop" in report.findings[2].detail

    assert len(report.recommendations) == 3


def test_partial_report(registry):

    workflow = AgentWorkflow(
        registry
    ).run(
        make_plan(
            "get_business_metrics",
            "unknown_tool",
            "get_product_revenue",
        )
    )

    report = AgentReportBuilder().build(
        workflow
    )

    assert report.status == "partial"

    assert len(report.findings) == 1

    assert "33,820" in report.executive_summary

    assert any(
        "stopped" in limitation
        for limitation in report.limitations
    )


def test_unavailable_report(registry):

    workflow = AgentWorkflow(
        registry
    ).run(
        make_plan("unknown_tool")
    )

    report = AgentReportBuilder().build(
        workflow
    )

    assert report.status == "unavailable"

    assert report.findings == ()


def test_schema_report(registry):

    workflow = AgentWorkflow(
        registry
    ).run(
        make_plan(
            "inspect_dataset_schema"
        )
    )

    report = AgentReportBuilder().build(
        workflow
    )

    assert report.status == "complete"

    assert "20 records" in report.findings[0].detail


def test_report_without_extra_ai_calls(dataframe):

    provider = make_provider()

    factory = Mock(
        return_value=nullcontext(provider)
    )

    result = asyncio.run(
        AgentService(factory).analyze(
            dataset_id="test-dataset",
            request=AgentAnalysisRequest(
                objective=OBJECTIVE,
                allow_external_ai=True,
            ),
            dataframe=dataframe,
        )
    )

    assert result.status == "success"

    assert result.report.status == "complete"

    assert result.workflow.successful_steps == 3

    provider.generate.assert_called_once()

    factory.assert_called_once()


def test_mcp_agent_service(dataframe):

    provider = make_provider()

    factory = Mock(
        return_value=nullcontext(provider)
    )

    result = asyncio.run(
        AgentService(factory).analyze(
            dataset_id="test-dataset",
            request=AgentAnalysisRequest(
                objective=OBJECTIVE,
                allow_external_ai=True,
                execution_mode="mcp",
            ),
            dataframe=dataframe,
        )
    )

    assert result.execution_mode == "mcp"

    assert result.status == "success"

    assert result.workflow.successful_steps == 3

    assert "33,820" in result.report.executive_summary

    provider.generate.assert_called_once()


def test_external_ai_consent(dataframe):

    factory = Mock()

    service = AgentService(
        factory
    )

    with pytest.raises(AgentPlanningError) as error:

        asyncio.run(
            service.analyze(
                dataset_id="test-dataset",
                request=AgentAnalysisRequest(
                    objective=OBJECTIVE,
                ),
                dataframe=dataframe,
            )
        )

    assert (
        error.value.code
        == "external_ai_disabled"
    )

    factory.assert_not_called()


def test_clarification_without_execution(dataframe):

    provider = make_provider(
        status="clarification_required",
        steps=[],
    )

    factory = Mock(
        return_value=nullcontext(provider)
    )

    result = asyncio.run(
        AgentService(factory).analyze(
            dataset_id="test-dataset",
            request=AgentAnalysisRequest(
                objective=OBJECTIVE,
                allow_external_ai=True,
            ),
            dataframe=dataframe,
        )
    )

    assert result.status == "clarification_required"

    assert result.workflow is None

    assert result.report is None


def test_invalid_plan_not_executed(dataframe):

    provider = make_provider(
        steps=[
            {
                "tool_name": "unknown_tool",
                "arguments": {},
            }
        ],
    )

    factory = Mock(
        return_value=nullcontext(provider)
    )

    with pytest.raises(AgentPlanningError) as error:

        asyncio.run(
            AgentService(factory).analyze(
                dataset_id="test-dataset",
                request=AgentAnalysisRequest(
                    objective=OBJECTIVE,
                    allow_external_ai=True,
                ),
                dataframe=dataframe,
            )
        )

    assert error.value.code == "invalid_plan"
