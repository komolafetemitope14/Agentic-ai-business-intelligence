from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import httpx2
import pytest

from google.genai import errors
from requests import exceptions as requests_errors

from backend.app.core.config import Settings
from backend.app.services.llm import gemini
from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMRequestError,
    LLMResponseError,
    LLMTimeoutError,
)
from backend.app.services.llm.error_handler import (
    classify_gemini_error,
    is_retryable_gemini_error,
)
from backend.app.services.llm.gemini import GeminiProvider


def make_api_error(status_code):
    """Create a simulated Gemini API exception."""

    error_class = (
        errors.ServerError
        if status_code >= 500
        else errors.ClientError
    )

    return error_class(
        status_code,
        {
            "error": {
                "code": status_code,
                "message": "Sensitive provider information",
                "status": "TEST_ERROR"
            }
        }
    )


@pytest.mark.parametrize(
    "status_code,expected_type,expected_message",
    [
        (
            400,
            LLMRequestError,
            "Gemini rejected the request."
        ),
        (
            401,
            LLMConfigurationError,
            "Gemini authentication or permission failed."
        ),
        (
            403,
            LLMConfigurationError,
            "Gemini authentication or permission failed."
        ),
        (
            404,
            LLMConfigurationError,
            "Gemini model or resource is unavailable."
        ),
        (
            408,
            LLMTimeoutError,
            "Gemini request timed out."
        ),
        (
            429,
            LLMRateLimitError,
            "Gemini API rate limit exceeded."
        ),
        (
            500,
            LLMRequestError,
            "Gemini service is temporarily unavailable."
        ),
        (
            502,
            LLMRequestError,
            "Gemini service is temporarily unavailable."
        ),
        (
            503,
            LLMRequestError,
            "Gemini service is temporarily unavailable."
        ),
        (
            504,
            LLMTimeoutError,
            "Gemini request timed out."
        ),
        (
            418,
            LLMRequestError,
            "Gemini API request failed."
        ),
    ]
)
def test_api_error_classification(
    status_code,
    expected_type,
    expected_message
):
    original = make_api_error(status_code)

    result = classify_gemini_error(original)

    assert type(result) is expected_type
    assert str(result) == expected_message

    assert (
        "Sensitive provider information"
        not in str(result)
    )


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectTimeout("Sensitive timeout"),
        httpx.ReadTimeout("Sensitive timeout"),
        httpx.WriteTimeout("Sensitive timeout"),
        httpx.PoolTimeout("Sensitive timeout"),
        httpx2.ConnectTimeout("Sensitive timeout"),
        httpx2.ReadTimeout("Sensitive timeout"),
        httpx2.WriteTimeout("Sensitive timeout"),
        httpx2.PoolTimeout("Sensitive timeout"),
        requests_errors.ConnectTimeout("Sensitive timeout"),
        requests_errors.ReadTimeout("Sensitive timeout"),
        TimeoutError("Sensitive timeout"),
    ]
)
def test_timeout_classification(error):
    result = classify_gemini_error(error)

    assert type(result) is LLMTimeoutError

    assert str(result) == (
        "Gemini request timed out."
    )


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("Sensitive connection error"),
        httpx.ReadError("Sensitive connection error"),
        httpx2.ConnectError("Sensitive connection error"),
        httpx2.ReadError("Sensitive connection error"),
        requests_errors.ConnectionError(
            "Sensitive connection error"
        ),
        ConnectionError("Sensitive connection error"),
    ]
)
def test_network_error_classification(error):
    result = classify_gemini_error(error)

    assert type(result) is LLMRequestError

    assert str(result) == (
        "Unable to connect to Gemini."
    )


def test_unknown_error_classification():
    original = RuntimeError(
        "Sensitive internal information"
    )

    result = classify_gemini_error(original)

    assert type(result) is LLMRequestError

    assert str(result) == (
        "Gemini request failed."
    )


@pytest.fixture
def provider_and_client(monkeypatch):
    """Create a provider with retries disabled for classification tests."""

    settings = Settings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key="test-gemini-key",
        gemini_model="test-gemini-model",
        llm_timeout_seconds=30,
        llm_max_retries=0
    )

    client = MagicMock()

    monkeypatch.setattr(
        gemini.genai,
        "Client",
        MagicMock(return_value=client)
    )

    with GeminiProvider(settings) as provider:
        yield provider, client


@pytest.mark.parametrize(
    "status_code,expected_type",
    [
        (401, LLMConfigurationError),
        (403, LLMConfigurationError),
        (404, LLMConfigurationError),
        (429, LLMRateLimitError),
        (503, LLMRequestError),
        (504, LLMTimeoutError),
    ]
)
def test_provider_raises_classified_api_error(
    provider_and_client,
    status_code,
    expected_type
):
    provider, client = provider_and_client

    client.models.generate_content.side_effect = (
        make_api_error(status_code)
    )

    with pytest.raises(expected_type) as captured:
        provider.generate(
            prompt="Example business question"
        )

    assert type(captured.value) is expected_type

    assert (
        "Sensitive provider information"
        not in str(captured.value)
    )

    assert captured.value.__suppress_context__ is True

    client.models.generate_content.assert_called_once()


@pytest.mark.parametrize(
    "error",
    [
        httpx.ReadTimeout("Sensitive timeout"),
        httpx2.ReadTimeout("Sensitive timeout"),
        requests_errors.ReadTimeout("Sensitive timeout"),
    ]
)
def test_provider_raises_timeout_error(
    provider_and_client,
    error
):
    provider, client = provider_and_client

    client.models.generate_content.side_effect = error

    with pytest.raises(
        LLMTimeoutError,
        match="Gemini request timed out."
    ):
        provider.generate(
            prompt="Example business question"
        )

    client.models.generate_content.assert_called_once()


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("Sensitive network error"),
        httpx2.ConnectError("Sensitive network error"),
        requests_errors.ConnectionError(
            "Sensitive network error"
        ),
    ]
)
def test_provider_raises_network_error(
    provider_and_client,
    error
):
    provider, client = provider_and_client

    client.models.generate_content.side_effect = error

    with pytest.raises(
        LLMRequestError,
        match="Unable to connect to Gemini."
    ):
        provider.generate(
            prompt="Example business question"
        )

    client.models.generate_content.assert_called_once()


def test_provider_handles_invalid_usage_metadata(
    provider_and_client
):
    provider, client = provider_and_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="Example response",
            usage_metadata=object()
        )
    )

    with pytest.raises(
        LLMResponseError,
        match="Unable to normalize Gemini response."
    ):
        provider.generate(
            prompt="Example business question"
        )


@pytest.mark.parametrize(
    "status_code,expected",
    [
        (400, False),
        (401, False),
        (403, False),
        (404, False),
        (408, False),
        (418, False),
        (429, False),
        (500, True),
        (501, False),
        (502, True),
        (503, True),
        (504, False),
    ]
)
def test_api_retry_eligibility(
    status_code,
    expected
):
    error = make_api_error(status_code)

    assert is_retryable_gemini_error(
        error
    ) is expected


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("Connection failure"),
        httpx2.ConnectError("Connection failure"),
    ]
)
def test_retryable_connection_errors(error):
    assert is_retryable_gemini_error(error) is True


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectTimeout("Timeout"),
        httpx.ReadTimeout("Timeout"),
        httpx.WriteTimeout("Timeout"),
        httpx2.ConnectTimeout("Timeout"),
        httpx2.ReadTimeout("Timeout"),
        httpx2.WriteTimeout("Timeout"),
        requests_errors.ConnectTimeout("Timeout"),
        requests_errors.ReadTimeout("Timeout"),
        TimeoutError("Timeout"),
        httpx.ReadError("Read failure"),
        httpx2.ReadError("Read failure"),
        httpx.WriteError("Write failure"),
        httpx2.WriteError("Write failure"),
        requests_errors.ConnectionError(
            "Connection failure"
        ),
        ConnectionError("Connection failure"),
        RuntimeError("Unexpected failure"),
        ValueError("Invalid value"),
    ]
)
def test_non_retryable_transport_and_unknown_errors(
    error
):
    assert is_retryable_gemini_error(error) is False
