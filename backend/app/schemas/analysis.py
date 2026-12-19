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

from backend.app.schemas.knowledge import (
    KnowledgeSource,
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

    use_knowledge: bool = False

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


class AnalysisKnowledge(BaseModel):
    """Describe knowledge retrieval and citation usage."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    status: Literal[
        "disabled",
        "available",
        "no_matches",
        "unavailable",
    ] = "disabled"

    sources: tuple[KnowledgeSource, ...] = ()

    citations: tuple[KnowledgeSource, ...] = ()

    latency_ms: float = Field(
        default=0,
        ge=0,
    )

    citation_status: Literal[
        "not_applicable",
        "resolved",
        "not_cited",
        "invalid",
    ] = "not_applicable"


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

    generation_metadata: GenerationMetadata | None

    total_latency_ms: float = Field(ge=0)

    knowledge: AnalysisKnowledge = Field(
        default_factory=AnalysisKnowledge,
    )

    @model_validator(mode="after")
    def validate_analysis_state(self):

        if self.status == "success":

            if (
                not self.sql
                or self.execution is None
                or self.explanation is None
                or self.generation_metadata is None
            ):
                raise ValueError(
                    "Successful analysis requires SQL, "
                    "execution results, an explanation "
                    "and generation metadata."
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

            if self.generation_metadata is None:

                if not (
                    self.status == "clarification_required"
                    and self.knowledge.status in (
                        "no_matches",
                        "unavailable",
                    )
                ):
                    raise ValueError(
                        "Generation metadata is required "
                        "unless knowledge retrieval "
                        "prevented SQL generation."
                    )

        return self
