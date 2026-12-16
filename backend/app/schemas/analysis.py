from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from backend.app.schemas.explanation import (
    ExplanationResult,
)
from backend.app.schemas.generation_metadata import (
    GenerationMetadata,
)
from backend.app.schemas.sql_execution import (
    SQLExecutionResult,
)
from backend.app.services.question_validation import (
    QuestionValidationError,
    QuestionValidationService,
)


class AnalysisRequest(BaseModel):
    """Represent a natural language analysis request."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    include_examples: bool = False

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:

        try:
            return QuestionValidationService().validate(
                value
            ).question

        except QuestionValidationError:
            raise ValueError(
                "The business question is invalid."
            ) from None


class AnalysisResponse(BaseModel):
    """Represent the complete AI analytical response."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        hide_input_in_errors=True,
    )

    dataset_id: str

    question: str

    status: Literal[
        "success",
        "unsupported",
        "clarification_required",
    ]

    message: str

    sql: str | None = None

    execution: SQLExecutionResult | None = None

    explanation: ExplanationResult | None = None

    generation_metadata: GenerationMetadata

    total_latency_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_analysis_state(self):

        if self.status == "success":

            if (
                not self.sql
                or self.execution is None
                or self.explanation is None
            ):
                raise ValueError(
                    "Successful analysis requires SQL, "
                    "execution results and an explanation."
                )

        else:

            if any(
                value is not None
                for value in (
                    self.sql,
                    self.execution,
                    self.explanation,
                )
            ):
                raise ValueError(
                    "Incomplete analysis cannot contain "
                    "executed query results."
                )

        return self
