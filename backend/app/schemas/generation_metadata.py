"""Structured metadata for AI-powered SQL generation."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.sql_generation import (
    SQLGenerationResponse,
)


class GenerationMetadata(BaseModel):
    """Operational metadata collected during SQL generation."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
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

    provider_latency_ms: float = Field(ge=0)

    generation_latency_ms: float = Field(ge=0)

    prompt_version: str = Field(min_length=1)

    prompt_strategy: Literal[
        "zero_shot",
        "few_shot",
    ]

    prompt_characters: int = Field(gt=0)

    security_signals: tuple[str, ...] = ()

    @property
    def has_token_usage(self) -> bool:
        """Determine whether any token usage was reported."""

        return any(
            value is not None
            for value in (
                self.input_tokens,
                self.output_tokens,
                self.total_tokens,
            )
        )

    @property
    def is_suspicious(self) -> bool:
        """Determine whether security signals were detected."""

        return bool(self.security_signals)


class SQLGenerationResult(BaseModel):
    """Combine a structured SQL response with its metadata."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    response: SQLGenerationResponse

    metadata: GenerationMetadata
