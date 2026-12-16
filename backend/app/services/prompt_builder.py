"""Construct provider-independent Text-to-SQL prompts."""

import json

from pydantic import ValidationError

from backend.app.schemas.database import DatabaseSchema

from backend.app.schemas.prompt import (
    LLMPrompt,
    TextToSQLPromptRequest,
)

from backend.app.prompts.text_to_sql import (
    TEXT_TO_SQL_SYSTEM_PROMPT,
    TEXT_TO_SQL_PROMPT_VERSION,
)

from backend.app.prompts.few_shot import (
    FEW_SHOT_SYSTEM_PROMPT,
    FEW_SHOT_PROMPT_VERSION,
)

from backend.app.services.question_validation import (
    QuestionValidationService,
    QuestionValidationError,
)

from backend.app.services.prompt_context import (
    PromptContextService,
)

from backend.app.services.schema_context import (
    SchemaContextError,
)

from backend.app.services.schema_security import (
    SchemaSecurityError,
)


class PromptBuildError(Exception):
    """Raised when a Text-to-SQL prompt cannot be constructed."""


class PromptBuilderService:
    """Coordinate validated Text-to-SQL prompt construction."""

    def __init__(
        self,
        question_validator: QuestionValidationService | None = None,
        context_service: PromptContextService | None = None
    ):
        self._question_validator = (
            question_validator
            if question_validator is not None
            else QuestionValidationService()
        )

        self._context_service = (
            context_service
            if context_service is not None
            else PromptContextService()
        )

    def build_prompt(
        self,
        question: str,
        schema: DatabaseSchema,
        *,
        include_examples: bool = False
    ) -> LLMPrompt:
        """Build a validated, versioned Text-to-SQL prompt."""

        if type(include_examples) is not bool:
            raise PromptBuildError(
                "Prompt example selection must be a boolean."
            )

        try:
            validated_question = (
                self._question_validator.validate(question)
            )

        except QuestionValidationError:
            raise PromptBuildError(
                "Invalid business question."
            ) from None

        try:
            request = TextToSQLPromptRequest(
                question=validated_question,
                database_schema=schema
            )

        except ValidationError:
            raise PromptBuildError(
                "Invalid prompt request."
            ) from None

        try:
            schema_context = (
                self._context_service.build_schema_context(
                    request.database_schema
                )
            )

        except (SchemaContextError, SchemaSecurityError):
            raise PromptBuildError(
                "Unable to prepare database schema context."
            ) from None

        payload = {
            "database_schema": schema_context,
            "business_question": request.question.question
        }

        try:
            user_prompt = json.dumps(
                payload,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False
            )

        except (TypeError, ValueError):
            raise PromptBuildError(
                "Unable to serialize prompt payload."
            ) from None

        if include_examples:
            system_prompt = FEW_SHOT_SYSTEM_PROMPT
            version = FEW_SHOT_PROMPT_VERSION

        else:
            system_prompt = TEXT_TO_SQL_SYSTEM_PROMPT
            version = TEXT_TO_SQL_PROMPT_VERSION

        try:
            return LLMPrompt(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                version=version
            )

        except ValidationError:
            raise PromptBuildError(
                "Constructed prompt violates prompt requirements."
            ) from None
