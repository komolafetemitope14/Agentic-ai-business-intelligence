from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter

from pydantic import (
    BaseModel,
    ValidationError,
)

from backend.app.schemas.agent_tools import (
    ToolDefinition,
    ToolExecutionResult,
    ToolOutcome,
)


class ToolInputError(Exception):
    """Represent an invalid tool execution request."""

    def __init__(
        self,
        code: str,
        message: str,
    ) -> None:

        self.code = code

        super().__init__(message)


@dataclass(frozen=True)
class ToolSpec:
    """Bind a registered tool to its schema and handler."""

    name: str

    description: str

    arguments: type[BaseModel]

    handler: Callable[
        [BaseModel],
        ToolOutcome,
    ]


class ToolRegistry:
    """Provide validated execution of approved tools."""

    def __init__(
        self,
        tools: tuple[ToolSpec, ...],
    ) -> None:

        self._tools: dict[str, ToolSpec] = {}

        for tool in tools:

            if not tool.name.strip():

                raise ValueError(
                    "Tool names cannot be empty."
                )

            if tool.name in self._tools:

                raise ValueError(
                    "Duplicate tool registration."
                )

            self._tools[tool.name] = tool

    def with_tools(
        self,
        tools: tuple[ToolSpec, ...],
    ) -> "ToolRegistry":

        return ToolRegistry(
            tools=(
                tuple(self._tools.values())
                + tools
            ),
        )

    def list_tools(
        self,
    ) -> tuple[ToolDefinition, ...]:

        return tuple(
            ToolDefinition(
                name=tool.name,
                description=tool.description,
                input_schema=(
                    tool.arguments.model_json_schema()
                ),
            )
            for tool in self._tools.values()
        )

    def validate_arguments(
        self,
        name: str,
        arguments: object,
    ) -> BaseModel:

        tool = self._tools.get(name)

        if tool is None:

            raise ToolInputError(
                "unknown_tool",
                "The requested tool is not registered.",
            )

        try:

            if not isinstance(arguments, dict):

                raise TypeError(
                    "Expected a tool argument object."
                )

            return tool.arguments.model_validate(
                arguments
            )

        except (
            ValidationError,
            TypeError,
            ValueError,
        ):

            raise ToolInputError(
                "invalid_arguments",
                "The tool arguments are invalid.",
            ) from None

    @staticmethod
    def _result(
        name: str,
        outcome: ToolOutcome,
        started: float,
    ) -> ToolExecutionResult:

        return ToolExecutionResult(
            tool_name=name,
            latency_ms=round(
                (perf_counter() - started) * 1000,
                3,
            ),
            **outcome.model_dump(),
        )

    def execute(
        self,
        name: str,
        arguments: object,
    ) -> ToolExecutionResult:

        started = perf_counter()

        try:

            validated = self.validate_arguments(
                name,
                arguments,
            )

        except ToolInputError as error:

            return self._result(
                name,
                ToolOutcome(
                    status="error",
                    message=str(error),
                    error_code=error.code,
                ),
                started,
            )

        try:

            outcome = self._tools[name].handler(
                validated
            )

            if not isinstance(
                outcome,
                ToolOutcome,
            ):

                raise TypeError(
                    "Invalid tool outcome."
                )

        except Exception:

            outcome = ToolOutcome(
                status="error",
                message=(
                    "The tool could not complete execution."
                ),
                error_code="execution_failed",
            )

        return self._result(
            name,
            outcome,
            started,
        )
