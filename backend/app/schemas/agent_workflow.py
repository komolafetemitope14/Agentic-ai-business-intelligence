from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    model_validator,
)

from backend.app.schemas.agent_tools import (
    ToolExecutionResult,
)


MAX_PLAN_STEPS = 8

MAX_AI_ANALYSIS_STEPS = 2


AgentStatus = Literal[
    "success",
    "partial",
    "clarification_required",
    "unsupported",
    "error",
]


class AgentStep(BaseModel):
    """Represent one approved tool execution request."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    tool_name: str = Field(
        min_length=1,
        max_length=80,
        pattern=r"^[a-z][a-z0-9_]*$",
    )

    arguments: dict[str, JsonValue] = Field(
        default_factory=dict,
        max_length=8,
    )


class AgentPlan(BaseModel):
    """Represent a bounded multi-step analytical plan."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    objective: str = Field(
        min_length=1,
        max_length=2000,
    )

    steps: tuple[AgentStep, ...] = Field(
        min_length=1,
        max_length=MAX_PLAN_STEPS,
    )

    @model_validator(mode="after")
    def validate_ai_budget(self):

        analysis_steps = sum(
            step.tool_name == "analyze_dataset"
            for step in self.steps
        )

        if analysis_steps > MAX_AI_ANALYSIS_STEPS:

            raise ValueError(
                "The plan exceeds its AI analysis budget."
            )

        return self


class AgentRunResult(BaseModel):
    """Represent a completed agent workflow."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    plan: AgentPlan

    status: AgentStatus

    message: str

    results: tuple[ToolExecutionResult, ...]

    planned_steps: int = Field(
        ge=1,
        le=MAX_PLAN_STEPS,
    )

    executed_steps: int = Field(
        ge=0,
        le=MAX_PLAN_STEPS,
    )

    successful_steps: int = Field(
        ge=0,
        le=MAX_PLAN_STEPS,
    )

    latency_ms: float = Field(ge=0)
