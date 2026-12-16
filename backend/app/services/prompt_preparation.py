"""Coordinate security-aware Text-to-SQL prompt preparation."""

from dataclasses import dataclass

from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.prompt import LLMPrompt

from backend.app.services.prompt_builder import (
    PromptBuilderService,
)

from backend.app.services.prompt_security import (
    PromptSecurityAssessment,
    PromptSecurityService,
)

from backend.app.services.question_validation import (
    QuestionValidationService,
)


@dataclass(frozen=True)
class PreparedPrompt:
    """A constructed prompt and its security assessment."""

    prompt: LLMPrompt
    security: PromptSecurityAssessment

    @property
    def is_suspicious(self) -> bool:
        """Return whether suspicious input was detected."""

        return self.security.is_suspicious


class PromptPreparationService:
    """Coordinate validation, assessment and prompt construction."""

    def __init__(
        self,
        question_validator: QuestionValidationService | None = None,
        security_service: PromptSecurityService | None = None,
        prompt_builder: PromptBuilderService | None = None,
    ):

        self._question_validator = (
            question_validator
            if question_validator is not None
            else QuestionValidationService()
        )

        self._security_service = (
            security_service
            if security_service is not None
            else PromptSecurityService()
        )

        self._prompt_builder = (
            prompt_builder
            if prompt_builder is not None
            else PromptBuilderService()
        )

    def prepare(
        self,
        question: str,
        schema: DatabaseSchema,
        include_examples: bool = False,
    ) -> PreparedPrompt:
        """Prepare a prompt without calling an LLM."""

        validated_question = (
            self._question_validator.validate(question)
        )

        security_assessment = (
            self._security_service.assess(
                validated_question.question
            )
        )

        prompt = self._prompt_builder.build_prompt(
            question=validated_question.question,
            schema=schema,
            include_examples=include_examples,
        )

        return PreparedPrompt(
            prompt=prompt,
            security=security_assessment,
        )
