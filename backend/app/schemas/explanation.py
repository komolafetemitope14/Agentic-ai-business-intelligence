from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BusinessExplanation(BaseModel):
    """Structured AI-generated business interpretation."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    summary: str = Field(
        min_length=1,
        max_length=2000,
    )

    insights: tuple[str, ...] = Field(
        default=(),
        max_length=5,
    )

    limitations: tuple[str, ...] = Field(
        default=(),
        max_length=5,
    )


class ExplanationResult(BaseModel):
    """Business explanation and generation metadata."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
    )

    status: Literal[
        "success",
        "empty_results",
        "fallback",
    ]

    explanation: BusinessExplanation

    provider: str | None = None

    model: str | None = None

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

    latency_ms: float = Field(
        default=0.0,
        ge=0,
        allow_inf_nan=False,
    )

    partial_results: bool = False
