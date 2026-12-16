"""Classify and sanitize SQL generation failures."""

from enum import Enum

from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMError,
    LLMRateLimitError,
    LLMRequestError,
    LLMResponseError,
    LLMTimeoutError,
)
from backend.app.services.prompt_builder import (
    PromptBuildError,
)
from backend.app.services.prompt_security import (
    PromptSecurityError,
)
from backend.app.services.question_validation import (
    QuestionValidationError,
)
from backend.app.services.sql_response_parser import (
    SQLResponseParseError,
)


class SQLGenerationErrorCode(str, Enum):
    """Stable application-level generation error codes."""

    INVALID_QUESTION = "invalid_question"

    PROMPT_PREPARATION_FAILED = (
        "prompt_preparation_failed"
    )

    PROVIDER_CONFIGURATION_ERROR = (
        "provider_configuration_error"
    )

    PROVIDER_RATE_LIMIT = "provider_rate_limit"

    PROVIDER_TIMEOUT = "provider_timeout"

    PROVIDER_REQUEST_FAILED = "provider_request_failed"

    INVALID_PROVIDER_RESPONSE = (
        "invalid_provider_response"
    )

    INVALID_GENERATED_RESPONSE = (
        "invalid_generated_response"
    )

    PROVIDER_ERROR = "provider_error"


class SQLGenerationError(Exception):
    """A classified and sanitized SQL generation failure."""

    def __init__(
        self,
        code: SQLGenerationErrorCode,
        message: str,
    ):
        super().__init__(message)

        self.code = code
        self.message = message

    def to_dict(self) -> dict[str, str]:
        """Return a serializable error representation."""

        return {
            "code": self.code.value,
            "message": self.message,
        }


class SQLGenerationErrorHandler:
    """Translate known dependency errors into generation errors."""

    HANDLED_EXCEPTIONS = (
        QuestionValidationError,
        PromptBuildError,
        PromptSecurityError,
        LLMError,
        SQLResponseParseError,
    )

    @staticmethod
    def classify(error: Exception) -> SQLGenerationError:
        """Classify a known generation dependency failure."""

        if isinstance(error, QuestionValidationError):
            return SQLGenerationError(
                SQLGenerationErrorCode.INVALID_QUESTION,
                "The business question is invalid.",
            )

        if isinstance(
            error,
            (PromptBuildError, PromptSecurityError),
        ):
            return SQLGenerationError(
                SQLGenerationErrorCode.PROMPT_PREPARATION_FAILED,
                "Unable to prepare the generation prompt.",
            )

        if isinstance(error, LLMConfigurationError):
            return SQLGenerationError(
                SQLGenerationErrorCode.PROVIDER_CONFIGURATION_ERROR,
                "The AI provider is not configured correctly.",
            )

        if isinstance(error, LLMRateLimitError):
            return SQLGenerationError(
                SQLGenerationErrorCode.PROVIDER_RATE_LIMIT,
                "The AI provider rate limit has been reached.",
            )

        if isinstance(error, LLMTimeoutError):
            return SQLGenerationError(
                SQLGenerationErrorCode.PROVIDER_TIMEOUT,
                "The AI provider request timed out.",
            )

        if isinstance(error, LLMResponseError):
            return SQLGenerationError(
                SQLGenerationErrorCode.INVALID_PROVIDER_RESPONSE,
                "The AI provider returned an invalid response.",
            )

        if isinstance(error, LLMRequestError):
            return SQLGenerationError(
                SQLGenerationErrorCode.PROVIDER_REQUEST_FAILED,
                "Unable to complete the AI provider request.",
            )

        if isinstance(error, SQLResponseParseError):
            return SQLGenerationError(
                SQLGenerationErrorCode.INVALID_GENERATED_RESPONSE,
                "The generated response violates the required format.",
            )

        if isinstance(error, LLMError):
            return SQLGenerationError(
                SQLGenerationErrorCode.PROVIDER_ERROR,
                "An AI provider error occurred.",
            )

        raise TypeError(
            "Unsupported generation exception type."
        )
