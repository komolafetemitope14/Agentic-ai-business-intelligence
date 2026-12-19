from time import perf_counter

from typing import (
    Literal,
    Protocol,
    TypedDict,
)

from langgraph.graph import (
    StateGraph,
    START,
    END,
)

from backend.app.schemas.agent_tools import (
    ToolExecutionResult,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentRunResult,
    AgentStatus,
)

from backend.app.services.agent.tool_registry import (
    ToolRegistry,
)


class AgentState(TypedDict):
    """Shared state for an analytical workflow."""

    plan: AgentPlan

    next_step: int

    results: tuple[
        ToolExecutionResult,
        ...,
    ]

    status: AgentStatus

    message: str


class AsyncToolExecutor(Protocol):
    """Represent an asynchronous tool executor."""

    async def execute(
        self,
        name: str,
        arguments: object,
    ) -> ToolExecutionResult:
        ...


class BaseAgentWorkflow:
    """Shared workflow routing and result handling."""

    def _compile(
        self,
        execute_tool,
    ):

        workflow = StateGraph(
            AgentState
        )

        workflow.add_node(
            "execute_tool",
            execute_tool,
        )

        workflow.add_node(
            "finish",
            self._finish,
        )

        workflow.add_edge(
            START,
            "execute_tool",
        )

        workflow.add_conditional_edges(
            "execute_tool",
            self._route,
            {
                "execute_tool": "execute_tool",
                "finish": "finish",
            },
        )

        workflow.add_edge(
            "finish",
            END,
        )

        return workflow.compile()

    @staticmethod
    def _initial_state(
        plan: AgentPlan,
    ) -> AgentState:

        return {
            "plan": plan,
            "next_step": 0,
            "results": (),
            "status": "error",
            "message": "",
        }

    @staticmethod
    def _update_state(
        state: AgentState,
        result: ToolExecutionResult,
    ) -> dict:

        return {
            "next_step": (
                state["next_step"] + 1
            ),
            "results": (
                state["results"] + (result,)
            ),
        }

    @staticmethod
    def _route(
        state: AgentState,
    ) -> Literal[
        "execute_tool",
        "finish",
    ]:

        last_result = state["results"][-1]

        if last_result.status != "success":

            return "finish"

        if (
            state["next_step"]
            >= len(state["plan"].steps)
        ):

            return "finish"

        return "execute_tool"

    @staticmethod
    def _finish(
        state: AgentState,
    ) -> dict:

        results = state["results"]

        successful_steps = sum(
            result.status == "success"
            for result in results
        )

        last_result = results[-1]

        if (
            successful_steps
            == len(state["plan"].steps)
        ):

            return {
                "status": "success",
                "message": (
                    "All analytical steps completed."
                ),
            }

        if successful_steps > 0:

            return {
                "status": "partial",
                "message": (
                    "The workflow stopped after "
                    "completing some analytical steps. "
                    + last_result.message
                ),
            }

        return {
            "status": last_result.status,
            "message": last_result.message,
        }

    @staticmethod
    def _build_result(
        plan: AgentPlan,
        state: AgentState,
        started: float,
    ) -> AgentRunResult:

        results = state["results"]

        return AgentRunResult(
            plan=plan,
            status=state["status"],
            message=state["message"],
            results=results,
            planned_steps=len(plan.steps),
            executed_steps=len(results),
            successful_steps=sum(
                result.status == "success"
                for result in results
            ),
            latency_ms=round(
                (perf_counter() - started) * 1000,
                3,
            ),
        )


class AgentWorkflow(BaseAgentWorkflow):
    """Execute plans using local synchronous tools."""

    def __init__(
        self,
        registry: ToolRegistry,
    ) -> None:

        self._registry = registry

        self._graph = self._compile(
            self._execute_tool
        )

    def _execute_tool(
        self,
        state: AgentState,
    ) -> dict:

        step = state["plan"].steps[
            state["next_step"]
        ]

        result = self._registry.execute(
            name=step.tool_name,
            arguments=step.arguments,
        )

        return self._update_state(
            state,
            result,
        )

    def run(
        self,
        plan: AgentPlan,
    ) -> AgentRunResult:

        started = perf_counter()

        final_state = self._graph.invoke(
            self._initial_state(plan),
            config={
                "recursion_limit": (
                    len(plan.steps) * 2 + 8
                ),
            },
        )

        return self._build_result(
            plan,
            final_state,
            started,
        )


class AsyncAgentWorkflow(BaseAgentWorkflow):
    """Execute plans using asynchronous external tools."""

    def __init__(
        self,
        executor: AsyncToolExecutor,
    ) -> None:

        self._executor = executor

        self._graph = self._compile(
            self._execute_tool
        )

    async def _execute_tool(
        self,
        state: AgentState,
    ) -> dict:

        step = state["plan"].steps[
            state["next_step"]
        ]

        result = await self._executor.execute(
            name=step.tool_name,
            arguments=step.arguments,
        )

        return self._update_state(
            state,
            result,
        )

    async def run(
        self,
        plan: AgentPlan,
    ) -> AgentRunResult:

        started = perf_counter()

        final_state = await self._graph.ainvoke(
            self._initial_state(plan),
            config={
                "recursion_limit": (
                    len(plan.steps) * 2 + 8
                ),
            },
        )

        return self._build_result(
            plan,
            final_state,
            started,
        )
