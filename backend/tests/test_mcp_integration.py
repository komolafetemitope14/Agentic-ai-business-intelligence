import asyncio

from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pandas as pd
import pytest

from mcp import Client

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
)

from backend.app.services.agent.workflow import (
    AsyncAgentWorkflow,
)

from backend.app.services.mcp.client import (
    MCPToolClient,
)

from backend.app.services.mcp.server import (
    build_mcp_server,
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
def server(dataframe):

    return build_mcp_server(
        dataset_id="test-dataset",
        dataframe=dataframe,
    )


def test_mcp_tool_discovery(server):

    async def run():

        async with Client(server) as client:

            tools = await client.list_tools()

            names = {
                tool.name
                for tool in tools.tools
            }

            assert names == {
                "inspect_dataset_schema",
                "get_business_metrics",
                "get_regional_revenue",
                "get_product_revenue",
            }

    asyncio.run(run())


def test_mcp_business_metrics(server):

    async def run():

        async with Client(server) as client:

            executor = MCPToolClient(
                client
            )

            result = await executor.execute(
                "get_business_metrics",
                {},
            )

            assert result.status == "success"

            metrics = result.data["metrics"]

            assert metrics["total_revenue"] == 33820

            assert metrics["total_profit"] == 9000

    asyncio.run(run())


def test_optional_tools(dataframe):

    server = build_mcp_server(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_external_ai=True,
        allow_knowledge=True,
    )

    async def run():

        async with Client(server) as client:

            tools = await client.list_tools()

            names = {
                tool.name
                for tool in tools.tools
            }

            assert len(names) == 6

            assert "analyze_dataset" in names

            assert (
                "retrieve_business_knowledge"
                in names
            )

    asyncio.run(run())


def test_client_permission_filter(dataframe):

    server = build_mcp_server(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_external_ai=True,
        allow_knowledge=True,
    )

    async def run():

        async with Client(server) as client:

            executor = MCPToolClient(
                client
            )

            names = await executor.discover()

            assert len(names) == 4

            assert "analyze_dataset" not in names

            assert (
                "retrieve_business_knowledge"
                not in names
            )

    asyncio.run(run())


def test_invalid_mcp_arguments(server):

    async def run():

        async with Client(server) as client:

            executor = MCPToolClient(
                client
            )

            result = await executor.execute(
                "get_business_metrics",
                {
                    "dataset_id": "another-dataset",
                },
            )

            assert result.status == "error"

            assert (
                result.error_code
                == "invalid_arguments"
            )

    asyncio.run(run())


def test_unknown_mcp_tool(server):

    async def run():

        async with Client(server) as client:

            executor = MCPToolClient(
                client
            )

            result = await executor.execute(
                "unknown_tool",
                {},
            )

            assert result.error_code == "unknown_tool"

    asyncio.run(run())


def test_invalid_mcp_response():

    client = AsyncMock()

    client.list_tools.return_value = Mock(
        tools=[
            Mock(
                name="get_business_metrics"
            )
        ]
    )

    client.list_tools.return_value.tools[0].name = (
        "get_business_metrics"
    )

    client.call_tool.return_value = Mock(
        is_error=False,
        structured_content={
            "unexpected": "response",
        },
    )

    async def run():

        executor = MCPToolClient(
            client
        )

        result = await executor.execute(
            "get_business_metrics",
            {},
        )

        assert result.status == "error"

        assert (
            result.error_code
            == "mcp_execution_failed"
        )

    asyncio.run(run())


def test_mcp_connection_failure():

    client = AsyncMock()

    client.list_tools.side_effect = RuntimeError(
        "Sensitive connection information"
    )

    async def run():

        executor = MCPToolClient(
            client
        )

        result = await executor.execute(
            "get_business_metrics",
            {},
        )

        assert result.status == "error"

        assert (
            result.error_code
            == "mcp_execution_failed"
        )

        assert "Sensitive" not in result.message

    asyncio.run(run())


def test_async_mcp_workflow(server):

    async def run():

        async with Client(server) as client:

            executor = MCPToolClient(
                client
            )

            workflow = AsyncAgentWorkflow(
                executor
            )

            plan = AgentPlan(
                objective=(
                    "Analyze business performance."
                ),
                steps=(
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

            result = await workflow.run(
                plan
            )

            assert result.status == "success"

            assert result.successful_steps == 3

    asyncio.run(run())


def test_mcp_workflow_stops_on_error(server):

    async def run():

        async with Client(server) as client:

            executor = MCPToolClient(
                client
            )

            workflow = AsyncAgentWorkflow(
                executor
            )

            plan = AgentPlan(
                objective="Analyze sales.",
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

            result = await workflow.run(
                plan
            )

            assert result.status == "partial"

            assert result.executed_steps == 2

            assert result.successful_steps == 1

    asyncio.run(run())
