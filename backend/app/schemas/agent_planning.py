from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
    MAX_PLAN_STEPS,
)


PlanningStatus = Literal[
    "ready",
    "clarification_required",
    "unsupported",
]


class PlanningCandidate(BaseModel):
    """Represent an untrusted AI-generated plan."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    status: PlanningStatus

    message: str = Field(
        min_length=1,
        max_length=500,
    )

    steps: list[AgentStep] = Field(
        max_length=MAX_PLAN_STEPS,
    )

    @model_validator(mode="after")
    def validate_candidate(self):

        if self.status == "ready":

            if not self.steps:

                raise ValueError(
                    "A ready plan requires execution steps."
                )

        elif self.steps:

            raise ValueError(
                "An incomplete plan cannot contain steps."
            )

        return self


class PlanningMetadata(BaseModel):
    """Record operational planning measurements."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    provider: str = Field(min_length=1)

    model: str = Field(min_length=1)

    input_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    output_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    total_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    prompt_version: str = "1.0.0"

    prompt_characters: int = Field(gt=0)

    latency_ms: float = Field(ge=0)


class AgentPlanningResult(BaseModel):
    """Represent the validated planning outcome."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    status: PlanningStatus

    message: str

    plan: AgentPlan | None = None

    metadata: PlanningMetadata

    @model_validator(mode="after")
    def validate_result(self):

        if (
            self.status == "ready"
            and self.plan is None
        ):

            raise ValueError(
                "A ready planning result requires a plan."
            )

        if (
            self.status != "ready"
            and self.plan is not None
        ):

            raise ValueError(
                "Incomplete planning cannot contain a plan."
            )

        return self
