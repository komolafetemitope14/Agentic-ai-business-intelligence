from types import SimpleNamespace
from unittest.mock import MagicMock, call

import httpx
import httpx2
import pytest

from google.genai import errors

from backend.app.core.config import Settings
from backend.app.services.llm import gemini
from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMRateLimitError,
    LLMRequestError,
    LLMResponse,
    LLMResponseError,
    LLMTimeoutError,
)
from backend.app.services.llm.gemini import GeminiProvider


def make_api_error(status_code):
    """Create a simulated Gemini API error."""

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


@pytest.fixture
def successful_response():
    """Create a simulated successful Gemini response."""

    return SimpleNamespace(
        text="SELECT SUM(revenue) FROM sales;",
        usage_metadata=SimpleNamespace(
            prompt_token_count=100,
            candidates_token_count=10,
            total_token_count=110
        )
    )


@pytest.fixture
def provider_factory(monkeypatch):
    """Create providers without network requests or real delays."""

    providers = []

    def create(
        max_retries=2,
        timeout_seconds=30,
        random_value=0.0
    ):
        settings = Settings(
            _env_file=None,
            llm_provider="gemini",
            gemini_api_key="test-gemini-key",
            gemini_model="test-gemini-model",
            llm_timeout_seconds=timeout_seconds,
            llm_max_retries=max_retries
        )

        client = MagicMock()

        constructor = MagicMock(
            return_value=client
        )

        monkeypatch.setattr(
            gemini.genai,
            "Client",
            constructor
        )

        provider = GeminiProvider(settings)

        providers.append(provider)

        sleep_mock = MagicMock()

        provider._retry_policy._sleep = sleep_mock

        provider._retry_policy._random_value = (
            lambda: random_value
        )

        return (
            provider,
            client,
            sleep_mock,
            constructor
        )

    yield create

    for provider in providers:
        provider.close()


def test_success_without_retry(
    provider_factory,
    successful_response
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.return_value = (
        successful_response
    )

    result = provider.generate(
        "Calculate total revenue."
    )

    assert isinstance(result, LLMResponse)

    assert result.content == (
        "SELECT SUM(revenue) FROM sales;"
    )

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


@pytest.mark.parametrize(
    "status_code",
    [500, 502, 503]
)
def test_recovery_after_server_failure(
    provider_factory,
    successful_response,
    status_code
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = [
        make_api_error(status_code),
        successful_response
    ]

    result = provider.generate(
        "Calculate total revenue."
    )

    assert isinstance(result, LLMResponse)

    assert client.models.generate_content.call_count == 2

    sleep_mock.assert_called_once_with(1.0)


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("Connection failed"),
        httpx2.ConnectError("Connection failed"),
    ]
)
def test_recovery_after_connection_failure(
    provider_factory,
    successful_response,
    error
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = [
        error,
        successful_response
    ]

    result = provider.generate(
        "Calculate total revenue."
    )

    assert isinstance(result, LLMResponse)

    assert client.models.generate_content.call_count == 2

    sleep_mock.assert_called_once_with(1.0)


def test_recovery_after_two_failures(
    provider_factory,
    successful_response
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = [
        make_api_error(503),
        make_api_error(502),
        successful_response
    ]

    result = provider.generate(
        "Calculate total revenue."
    )

    assert result.provider == "gemini"
    assert result.model == "test-gemini-model"

    assert result.input_tokens == 100
    assert result.output_tokens == 10
    assert result.total_tokens == 110

    assert client.models.generate_content.call_count == 3

    assert sleep_mock.call_args_list == [
        call(1.0),
        call(2.0)
    ]


def test_retry_exhaustion(provider_factory):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = (
        make_api_error(503)
    )

    with pytest.raises(
        LLMRequestError,
        match="Gemini service is temporarily unavailable."
    ) as captured:
        provider.generate(
            "Calculate total revenue."
        )

    assert client.models.generate_content.call_count == 3

    assert sleep_mock.call_args_list == [
        call(1.0),
        call(2.0)
    ]

    assert (
        "Sensitive provider information"
        not in str(captured.value)
    )

    assert captured.value.__suppress_context__ is True


@pytest.mark.parametrize(
    "status_code,expected_error",
    [
        (400, LLMRequestError),
        (401, LLMConfigurationError),
        (403, LLMConfigurationError),
        (404, LLMConfigurationError),
        (408, LLMTimeoutError),
        (429, LLMRateLimitError),
        (501, LLMRequestError),
        (504, LLMTimeoutError),
    ]
)
def test_non_retryable_api_errors(
    provider_factory,
    status_code,
    expected_error
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = (
        make_api_error(status_code)
    )

    with pytest.raises(expected_error) as captured:
        provider.generate(
            "Calculate total revenue."
        )

    assert type(captured.value) is expected_error

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectTimeout("Timeout"),
        httpx.ReadTimeout("Timeout"),
        httpx.WriteTimeout("Timeout"),
        httpx2.ConnectTimeout("Timeout"),
        httpx2.ReadTimeout("Timeout"),
        httpx2.WriteTimeout("Timeout"),
        TimeoutError("Timeout"),
    ]
)
def test_timeouts_are_not_retried(
    provider_factory,
    error
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = error

    with pytest.raises(LLMTimeoutError):
        provider.generate(
            "Calculate total revenue."
        )

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        httpx.ReadError("Read failure"),
        httpx.WriteError("Write failure"),
        httpx2.ReadError("Read failure"),
        httpx2.WriteError("Write failure"),
        RuntimeError("Unexpected failure"),
    ]
)
def test_other_failures_are_not_retried(
    provider_factory,
    error
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = error

    with pytest.raises(LLMRequestError):
        provider.generate(
            "Calculate total revenue."
        )

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


def test_retries_disabled(provider_factory):
    provider, client, sleep_mock, _ = (
        provider_factory(max_retries=0)
    )

    client.models.generate_content.side_effect = (
        make_api_error(503)
    )

    with pytest.raises(LLMRequestError):
        provider.generate(
            "Calculate total revenue."
        )

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


def test_maximum_retry_configuration(
    provider_factory
):
    provider, client, sleep_mock, _ = (
        provider_factory(max_retries=5)
    )

    client.models.generate_content.side_effect = (
        make_api_error(503)
    )

    with pytest.raises(LLMRequestError):
        provider.generate(
            "Calculate total revenue."
        )

    assert client.models.generate_content.call_count == 6

    assert sleep_mock.call_args_list == [
        call(1.0),
        call(2.0),
        call(4.0),
        call(8.0),
        call(8.0)
    ]


def test_retry_stops_on_permanent_failure(
    provider_factory
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = [
        make_api_error(503),
        make_api_error(401)
    ]

    with pytest.raises(LLMConfigurationError):
        provider.generate(
            "Calculate total revenue."
        )

    assert client.models.generate_content.call_count == 2

    sleep_mock.assert_called_once_with(1.0)


def test_retry_stops_on_rate_limit(
    provider_factory
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.side_effect = [
        make_api_error(503),
        make_api_error(429)
    ]

    with pytest.raises(LLMRateLimitError):
        provider.generate(
            "Calculate total revenue."
        )

    assert client.models.generate_content.call_count == 2

    sleep_mock.assert_called_once_with(1.0)


def test_request_arguments_preserved_across_retries(
    provider_factory,
    successful_response
):
    provider, client, _, _ = provider_factory()

    client.models.generate_content.side_effect = [
        make_api_error(503),
        successful_response
    ]

    provider.generate(
        prompt="Calculate total revenue.",
        system_prompt="You are a business analyst."
    )

    requests = (
        client.models.generate_content.call_args_list
    )

    assert len(requests) == 2

    assert requests[0] == requests[1]

    assert requests[0].kwargs["model"] == (
        "test-gemini-model"
    )

    assert requests[0].kwargs["contents"] == (
        "Calculate total revenue."
    )

    assert (
        requests[0].kwargs["config"].system_instruction
        == "You are a business analyst."
    )


@pytest.mark.parametrize(
    "content",
    [None, "", "   "]
)
def test_invalid_response_is_not_retried(
    provider_factory,
    content
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text=content,
            usage_metadata=None
        )
    )

    with pytest.raises(LLMResponseError):
        provider.generate(
            "Calculate total revenue."
        )

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


def test_invalid_usage_is_not_retried(
    provider_factory
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="Example response",
            usage_metadata=object()
        )
    )

    with pytest.raises(LLMResponseError):
        provider.generate(
            "Calculate total revenue."
        )

    client.models.generate_content.assert_called_once()

    sleep_mock.assert_not_called()


def test_empty_prompt_never_calls_provider(
    provider_factory
):
    provider, client, sleep_mock, _ = (
        provider_factory()
    )

    with pytest.raises(LLMRequestError):
        provider.generate("   ")

    client.models.generate_content.assert_not_called()

    sleep_mock.assert_not_called()


@pytest.mark.parametrize(
    "timeout_seconds,expected_milliseconds",
    [
        (0.0001, 1),
        (15, 15000),
        (30, 30000),
        (120, 120000),
    ]
)
def test_sdk_timeout_configuration(
    provider_factory,
    timeout_seconds,
    expected_milliseconds
):
    _, _, _, constructor = provider_factory(
        timeout_seconds=timeout_seconds
    )

    options = (
        constructor.call_args.kwargs["http_options"]
    )

    assert options.timeout == expected_milliseconds

    assert options.retry_options.attempts == 1


def test_sdk_retries_remain_disabled(
    provider_factory
):
    _, _, _, constructor = provider_factory(
        max_retries=5
    )

    options = (
        constructor.call_args.kwargs["http_options"]
    )

    assert options.retry_options.attempts == 1


def test_jitter_applied_during_recovery(
    provider_factory,
    successful_response
):
    provider, client, sleep_mock, _ = (
        provider_factory(random_value=0.5)
    )

    client.models.generate_content.side_effect = [
        make_api_error(503),
        make_api_error(502),
        successful_response
    ]

    provider.generate(
        "Calculate total revenue."
    )

    assert sleep_mock.call_args_list == [
        call(1.125),
        call(2.25)
    ]
