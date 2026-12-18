from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    field_validator,
)

from backend.app.schemas.analysis import (
    AnalysisRequest,
)


ToolStatus = Literal[
    "success",
    "clarification_required",
    "unsupported",
    "error",
]


class ToolArguments(BaseModel):
    """Base schema for validated tool arguments."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
    )


class EmptyToolArguments(ToolArguments):
    """Represent a tool that requires no arguments."""


class QuestionToolArguments(ToolArguments):
    """Represent a validated business question."""

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    @field_validator("question")
    @classmethod
    def validate_question(
        cls,
        value: str,
    ) -> str:

        return AnalysisRequest(
            question=value
        ).question


class AnalysisToolArguments(
    QuestionToolArguments
):
    """Represent arguments for analytical queries."""

    include_examples: bool = False

    use_knowledge: bool = False


class ToolDefinition(BaseModel):
    """Describe an available agent tool."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    name: str

    description: str

    input_schema: dict[str, JsonValue]


class ToolOutcome(BaseModel):
    """Represent the business outcome of a tool."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    status: ToolStatus

    message: str

    data: dict[str, JsonValue] | None = None

    error_code: str | None = None


class ToolExecutionResult(ToolOutcome):
    """Represent a tool outcome with execution metadata."""

    tool_name: str

    latency_ms: float = Field(ge=0)
