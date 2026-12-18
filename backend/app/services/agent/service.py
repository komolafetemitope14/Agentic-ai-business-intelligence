import asyncio

from collections.abc import Callable
from contextlib import AbstractContextManager
from time import perf_counter

import pandas as pd

from mcp import Client

from backend.app.schemas.agent_analysis import (
    AgentAnalysisRequest,
    AgentAnalysisResponse,
)

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)

from backend.app.services.agent.planner import (
    AgentPlanner,
    AgentPlanningError,
)

from backend.app.services.agent.report_builder import (
    AgentReportBuilder,
)

from backend.app.services.agent.workflow import (
    AgentWorkflow,
    AsyncAgentWorkflow,
)

from backend.app.services.llm.base import (
    LLMProvider,
)

from backend.app.services.llm.factory import (
    create_llm_provider,
)

from backend.app.services.mcp.client import (
    MCPToolClient,
)

from backend.app.services.mcp.server import (
    build_mcp_server,
)


class AgentService:
    """Coordinate agent planning, tools and reporting."""

    def __init__(
        self,
        provider_factory: Callable[
            [],
            AbstractContextManager[LLMProvider],
        ] | None = None,
    ) -> None:

        self._provider_factory = (
            provider_factory
            if provider_factory is not None
            else create_llm_provider
        )

        self._report_builder = (
            AgentReportBuilder()
        )

    def _plan(
        self,
        request,
        registry,
    ):

        with self._provider_factory() as provider:

            planner = AgentPlanner(
                provider=provider,
                registry=registry,
                allow_external_ai=(
                    request.allow_external_ai
                ),
                allow_knowledge=(
                    request.use_knowledge
                ),
                allow_ai_analysis=(
                    request.allow_ai_analysis
                ),
            )

            return planner.plan(
                request.objective
            )

    @staticmethod
    def _elapsed_ms(
        started: float,
    ) -> float:

        return round(
            (perf_counter() - started) * 1000,
            3,
        )

    async def analyze(
        self,
        dataset_id: str,
        request: AgentAnalysisRequest,
        dataframe: pd.DataFrame,
    ) -> AgentAnalysisResponse:

        started = perf_counter()

        if not request.allow_external_ai:

            raise AgentPlanningError(
                "external_ai_disabled",
                "External AI planning is not authorized.",
            )

        registry = build_agent_registry(
            dataset_id=dataset_id,
            dataframe=dataframe,
            allow_external_ai=(
                request.allow_ai_analysis
            ),
            allow_knowledge=(
                request.use_knowledge
            ),
            provider_factory=(
                self._provider_factory
            ),
        )

        planning = await asyncio.to_thread(
            self._plan,
            request,
            registry,
        )

        if planning.plan is None:

            return AgentAnalysisResponse(
                dataset_id=dataset_id,
                objective=request.objective,
                status=planning.status,
                message=planning.message,
                execution_mode=(
                    request.execution_mode
                ),
                planning=planning,
                total_latency_ms=(
                    self._elapsed_ms(started)
                ),
            )

        if request.execution_mode == "local":

            workflow = await asyncio.to_thread(
                AgentWorkflow(registry).run,
                planning.plan,
            )

        else:

            server = build_mcp_server(
                dataset_id=dataset_id,
                dataframe=dataframe,
                allow_external_ai=(
                    request.allow_ai_analysis
                ),
                allow_knowledge=(
                    request.use_knowledge
                ),
                provider_factory=(
                    self._provider_factory
                ),
            )

            async with Client(
                server,
                read_timeout_seconds=180,
            ) as connection:

                executor = MCPToolClient(
                    connection,
                    allow_external_ai=(
                        request.allow_ai_analysis
                    ),
                    allow_knowledge=(
                        request.use_knowledge
                    ),
                )

                workflow = await AsyncAgentWorkflow(
                    executor
                ).run(
                    planning.plan
                )

        report = self._report_builder.build(
            workflow
        )

        return AgentAnalysisResponse(
            dataset_id=dataset_id,
            objective=request.objective,
            status=workflow.status,
            message=workflow.message,
            execution_mode=(
                request.execution_mode
            ),
            planning=planning,
            workflow=workflow,
            report=report,
            total_latency_ms=(
                self._elapsed_ms(started)
            ),
        )
