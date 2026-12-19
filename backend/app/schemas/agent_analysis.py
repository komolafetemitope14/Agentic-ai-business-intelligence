from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from backend.app.schemas.analysis import (
    AnalysisRequest,
)

from backend.app.schemas.agent_planning import (
    AgentPlanningResult,
)

from backend.app.schemas.agent_report import (
    AgentReport,
)

from backend.app.schemas.agent_workflow import (
    AgentRunResult,
    AgentStatus,
)


class AgentAnalysisRequest(BaseModel):
    """Represent an agentic business analysis request."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    objective: str = Field(
        min_length=1,
        max_length=2000,
    )

    allow_external_ai: bool = False

    allow_ai_analysis: bool = False

    use_knowledge: bool = False

    execution_mode: Literal[
        "local",
        "mcp",
    ] = "local"

    @field_validator("objective")
    @classmethod
    def validate_objective(
        cls,
        value: str,
    ) -> str:

        return AnalysisRequest(
            question=value
        ).question


class AgentAnalysisResponse(BaseModel):
    """Combine planning, execution and reporting."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    dataset_id: str

    objective: str

    status: AgentStatus

    message: str

    execution_mode: Literal[
        "local",
        "mcp",
    ]

    planning: AgentPlanningResult

    workflow: AgentRunResult | None = None

    report: AgentReport | None = None

    total_latency_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_state(self):

        if self.planning.status == "ready":

            if (
                self.workflow is None
                or self.report is None
            ):

                raise ValueError(
                    "Completed planning requires "
                    "workflow and report results."
                )

            if self.status != self.workflow.status:

                raise ValueError(
                    "Inconsistent workflow status."
                )

        else:

            if (
                self.workflow is not None
                or self.report is not None
            ):

                raise ValueError(
                    "Incomplete planning cannot "
                    "contain executed workflow results."
                )

            if self.status != self.planning.status:

                raise ValueError(
                    "Inconsistent planning status."
                )

        return self
