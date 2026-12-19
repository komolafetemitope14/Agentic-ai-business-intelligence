"""Structured response models for AI-powered SQL generation."""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


MAX_SQL_CHARACTERS = 10_000

MAX_EXPLANATION_CHARACTERS = 2_000


SQLGenerationStatus = Literal[
    "success",
    "unsupported",
    "clarification_required",
]


class SQLGenerationResponse(BaseModel):
    """Validated response returned by a Text-to-SQL model.

    Structural validation does not establish SQL safety,
    correctness, or authorization.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    status: SQLGenerationStatus

    sql: str | None = Field(
        ...,
        min_length=1,
        max_length=MAX_SQL_CHARACTERS,
    )

    explanation: str = Field(
        ...,
        min_length=1,
        max_length=MAX_EXPLANATION_CHARACTERS,
    )

    @field_validator("sql")
    @classmethod
    def validate_sql(
        cls,
        value: str | None,
    ) -> str | None:
        """Reject blank SQL and normalize outer whitespace."""

        if value is None:
            return None

        normalized = value.strip()

        if not normalized:
            raise ValueError(
                "SQL cannot be blank."
            )

        return normalized

    @field_validator("explanation")
    @classmethod
    def validate_explanation(
        cls,
        value: str,
    ) -> str:
        """Reject blank explanations."""

        normalized = value.strip()

        if not normalized:
            raise ValueError(
                "Explanation cannot be blank."
            )

        return normalized

    @model_validator(mode="after")
    def validate_response_consistency(
        self,
    ) -> "SQLGenerationResponse":
        """Ensure that status and SQL agree."""

        if self.status == "success":
            if self.sql is None:
                raise ValueError(
                    "Successful responses must contain SQL."
                )

        elif self.sql is not None:
            raise ValueError(
                "Non-successful responses must not contain SQL."
            )

        return self

    @property
    def is_success(self) -> bool:
        """Indicate whether SQL generation succeeded."""

        return self.status == "success"

    @property
    def requires_clarification(self) -> bool:
        """Indicate whether additional information is needed."""

        return self.status == "clarification_required"

    @property
    def is_unsupported(self) -> bool:
        """Indicate whether the request is unsupported."""

        return self.status == "unsupported"
