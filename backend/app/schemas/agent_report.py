from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


class ReportFinding(BaseModel):
    """Represent a finding linked to a tool execution."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    source_step: int = Field(ge=1)

    tool_name: str

    headline: str

    detail: str


class ReportRecommendation(BaseModel):
    """Represent a recommendation linked to evidence."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    source_step: int = Field(ge=1)

    recommendation: str


class AgentReport(BaseModel):
    """Represent a structured management report."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    status: Literal[
        "complete",
        "partial",
        "unavailable",
    ]

    title: str = (
        "Business Intelligence Management Report"
    )

    objective: str

    executive_summary: str

    findings: tuple[ReportFinding, ...] = ()

    recommendations: tuple[
        ReportRecommendation,
        ...,
    ] = ()

    limitations: tuple[str, ...] = ()
