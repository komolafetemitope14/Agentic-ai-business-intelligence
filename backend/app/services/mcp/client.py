from time import perf_counter

from mcp import Client

from pydantic import ValidationError

from backend.app.schemas.agent_tools import (
    AnalysisToolArguments,
    EmptyToolArguments,
    QuestionToolArguments,
    ToolExecutionResult,
)


READ_ONLY_TOOLS = frozenset(
    {
        "inspect_dataset_schema",
        "get_business_metrics",
        "get_regional_revenue",
        "get_product_revenue",
    }
)


class MCPToolClient:
    """Execute approved MCP business tools."""

    def __init__(
        self,
        client: Client,
        *,
        allow_external_ai: bool = False,
        allow_knowledge: bool = False,
    ) -> None:

        self._client = client

        self._allow_knowledge = (
            allow_knowledge
        )

        self._allowed_tools = set(
            READ_ONLY_TOOLS
        )

        if allow_knowledge:

            self._allowed_tools.add(
                "retrieve_business_knowledge"
            )

        if allow_external_ai:

            self._allowed_tools.add(
                "analyze_dataset"
            )

        self._available_tools: set[str] | None = None

    async def discover(
        self,
    ) -> tuple[str, ...]:

        response = await self._client.list_tools()

        self._available_tools = {
            tool.name
            for tool in response.tools
            if tool.name in self._allowed_tools
        }

        return tuple(
            sorted(self._available_tools)
        )

    @staticmethod
    def _error(
        name: str,
        code: str,
        message: str,
        started: float,
    ) -> ToolExecutionResult:

        return ToolExecutionResult(
            tool_name=name,
            status="error",
            message=message,
            error_code=code,
            latency_ms=round(
                (perf_counter() - started) * 1000,
                3,
            ),
        )

    async def execute(
        self,
        name: str,
        arguments: object,
    ) -> ToolExecutionResult:

        started = perf_counter()

        if name not in self._allowed_tools:

            return self._error(
                name,
                "unknown_tool",
                "The MCP tool is not permitted.",
                started,
            )

        try:

            if not isinstance(arguments, dict):

                raise TypeError(
                    "Expected an argument object."
                )

            if name == "analyze_dataset":

                validated = (
                    AnalysisToolArguments.model_validate(
                        arguments
                    )
                )

                if (
                    validated.use_knowledge
                    and not self._allow_knowledge
                ):

                    raise ValueError(
                        "Knowledge access is disabled."
                    )

            elif name == "retrieve_business_knowledge":

                validated = (
                    QuestionToolArguments.model_validate(
                        arguments
                    )
                )

            else:

                validated = (
                    EmptyToolArguments.model_validate(
                        arguments
                    )
                )

        except (
            ValidationError,
            TypeError,
            ValueError,
        ):

            return self._error(
                name,
                "invalid_arguments",
                "The MCP tool arguments are invalid.",
                started,
            )

        try:

            if self._available_tools is None:

                await self.discover()

            if name not in self._available_tools:

                return self._error(
                    name,
                    "tool_unavailable",
                    "The MCP server does not offer this tool.",
                    started,
                )

            response = await self._client.call_tool(
                name,
                validated.model_dump(
                    mode="json"
                ),
            )

            if (
                response.is_error
                or response.structured_content is None
            ):

                raise ValueError(
                    "Invalid MCP tool response."
                )

            result = ToolExecutionResult.model_validate(
                response.structured_content
            )

            if result.tool_name != name:

                raise ValueError(
                    "Unexpected MCP tool response."
                )

            return result

        except Exception:

            return self._error(
                name,
                "mcp_execution_failed",
                "The MCP tool could not complete execution.",
                started,
            )
