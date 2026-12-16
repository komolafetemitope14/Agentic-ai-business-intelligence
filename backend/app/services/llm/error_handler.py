import httpx
import httpx2

from google.genai import errors
from requests import exceptions as requests_errors

from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMRequestError,
    LLMTimeoutError,
)


TIMEOUT_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx2.TimeoutException,
    requests_errors.Timeout,
    TimeoutError,
)


TRANSPORT_EXCEPTIONS = (
    httpx.TransportError,
    httpx2.TransportError,
    requests_errors.ConnectionError,
    ConnectionError,
)


RETRYABLE_CONNECTION_EXCEPTIONS = (
    httpx.ConnectError,
    httpx2.ConnectError,
)


RETRYABLE_STATUS_CODES = frozenset({
    500,
    502,
    503
})


def is_retryable_gemini_error(
    error: Exception
) -> bool:
    """Determine whether a Gemini request can be retried."""

    if isinstance(error, TIMEOUT_EXCEPTIONS):
        return False

    if isinstance(error, errors.APIError):
        return error.code in RETRYABLE_STATUS_CODES

    if isinstance(
        error,
        RETRYABLE_CONNECTION_EXCEPTIONS
    ):
        return True

    return False


def classify_gemini_error(
    error: Exception
) -> Exception:
    """Convert Gemini errors into sanitized application exceptions."""

    if isinstance(error, TIMEOUT_EXCEPTIONS):
        return LLMTimeoutError(
            "Gemini request timed out."
        )

    if isinstance(error, errors.APIError):
        status_code = error.code

        if status_code in (401, 403):
            return LLMConfigurationError(
                "Gemini authentication or permission failed."
            )

        if status_code == 404:
            return LLMConfigurationError(
                "Gemini model or resource is unavailable."
            )

        if status_code == 429:
            return LLMRateLimitError(
                "Gemini API rate limit exceeded."
            )

        if status_code in (408, 504):
            return LLMTimeoutError(
                "Gemini request timed out."
            )

        if status_code == 400:
            return LLMRequestError(
                "Gemini rejected the request."
            )

        if (
            isinstance(status_code, int)
            and 500 <= status_code < 600
        ):
            return LLMRequestError(
                "Gemini service is temporarily unavailable."
            )

        return LLMRequestError(
            "Gemini API request failed."
        )

    if isinstance(error, TRANSPORT_EXCEPTIONS):
        return LLMRequestError(
            "Unable to connect to Gemini."
        )

    return LLMRequestError(
        "Gemini request failed."
    )
