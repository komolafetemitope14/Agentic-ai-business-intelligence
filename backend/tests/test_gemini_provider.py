from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from backend.app.core.config import Settings
from backend.app.services.llm import gemini
from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMProvider,
    LLMRequestError,
    LLMResponse,
    LLMResponseError,
)
from backend.app.services.llm.gemini import GeminiProvider


@pytest.fixture
def settings():
    """Create isolated settings using fake credentials."""

    return Settings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key="test-gemini-key",
        gemini_model="test-gemini-model",
        llm_timeout_seconds=30,
        llm_max_retries=2
    )


@pytest.fixture
def mock_client(monkeypatch):
    """Replace the external Gemini client with a local mock."""

    client = MagicMock()

    constructor = MagicMock(
        return_value=client
    )

    monkeypatch.setattr(
        gemini.genai,
        "Client",
        constructor
    )

    return client, constructor


@pytest.fixture
def provider(settings, mock_client):
    """Create a provider without accessing the external API."""

    with GeminiProvider(settings) as instance:
        yield instance


def test_provider_implements_interface(provider):
    assert isinstance(provider, LLMProvider)


def test_provider_name(provider):
    assert provider.provider_name == "gemini"


def test_model_name(provider):
    assert provider.model_name == "test-gemini-model"


def test_client_initialization(settings, mock_client):
    client, constructor = mock_client

    with GeminiProvider(settings):
        constructor.assert_called_once()

        arguments = constructor.call_args.kwargs

        assert arguments["api_key"] == "test-gemini-key"
        assert arguments["vertexai"] is False

        options = arguments["http_options"]

        assert options.timeout == 30000
        assert options.retry_options.attempts == 1

    client.close.assert_called_once()


@pytest.mark.parametrize(
    "api_key",
    [
        None,
        "",
        "   ",
        "YOUR_ACTUAL_GEMINI_API_KEY",
    ]
)
def test_missing_api_key(
    settings,
    mock_client,
    api_key
):
    invalid_settings = Settings(
        _env_file=None,
        gemini_api_key=api_key,
        gemini_model="test-gemini-model"
    )

    with pytest.raises(
        LLMConfigurationError,
        match="Gemini API key is not configured."
    ):
        GeminiProvider(invalid_settings)

    _, constructor = mock_client

    constructor.assert_not_called()


@pytest.mark.parametrize(
    "model",
    [
        "",
        "   ",
    ]
)
def test_missing_model(mock_client, model):
    invalid_settings = Settings(
        _env_file=None,
        gemini_api_key="test-gemini-key",
        gemini_model=model
    )

    with pytest.raises(
        LLMConfigurationError,
        match="Gemini model is not configured."
    ):
        GeminiProvider(invalid_settings)

    _, constructor = mock_client

    constructor.assert_not_called()


def test_client_initialization_failure(
    settings,
    mock_client
):
    _, constructor = mock_client

    constructor.side_effect = RuntimeError(
        "Sensitive internal error"
    )

    with pytest.raises(
        LLMConfigurationError
    ) as error:
        GeminiProvider(settings)

    assert str(error.value) == (
        "Unable to initialize Gemini client."
    )


def test_generate_standardized_response(
    provider,
    mock_client
):
    client, _ = mock_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="SELECT SUM(revenue) FROM sales;",
            usage_metadata=SimpleNamespace(
                prompt_token_count=100,
                candidates_token_count=10,
                total_token_count=110
            )
        )
    )

    response = provider.generate(
        prompt="What is our total revenue?"
    )

    assert isinstance(response, LLMResponse)

    assert response.content == (
        "SELECT SUM(revenue) FROM sales;"
    )

    assert response.provider == "gemini"
    assert response.model == "test-gemini-model"
    assert response.input_tokens == 100
    assert response.output_tokens == 10
    assert response.total_tokens == 110


def test_generate_passes_correct_arguments(
    provider,
    mock_client
):
    client, _ = mock_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="Example response",
            usage_metadata=None
        )
    )

    provider.generate(
        prompt="Calculate total revenue.",
        system_prompt="You are a business analyst."
    )

    client.models.generate_content.assert_called_once()

    arguments = (
        client.models.generate_content.call_args.kwargs
    )

    assert arguments["model"] == "test-gemini-model"

    assert arguments["contents"] == (
        "Calculate total revenue."
    )

    assert arguments["config"].system_instruction == (
        "You are a business analyst."
    )


def test_generate_without_system_prompt(
    provider,
    mock_client
):
    client, _ = mock_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="Example response",
            usage_metadata=None
        )
    )

    provider.generate(
        prompt="Example question"
    )

    arguments = (
        client.models.generate_content.call_args.kwargs
    )

    assert arguments["config"].system_instruction is None


def test_missing_token_usage(provider, mock_client):
    client, _ = mock_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="Example response",
            usage_metadata=None
        )
    )

    response = provider.generate(
        prompt="Example question"
    )

    assert response.input_tokens is None
    assert response.output_tokens is None
    assert response.total_tokens is None


@pytest.mark.parametrize(
    "prompt",
    [
        "",
        "   ",
    ]
)
def test_empty_prompt(
    provider,
    mock_client,
    prompt
):
    client, _ = mock_client

    with pytest.raises(
        LLMRequestError,
        match="Prompt cannot be empty."
    ):
        provider.generate(prompt=prompt)

    client.models.generate_content.assert_not_called()


@pytest.mark.parametrize(
    "content",
    [
        None,
        "",
        "   ",
    ]
)
def test_empty_response(
    provider,
    mock_client,
    content
):
    client, _ = mock_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text=content,
            usage_metadata=None
        )
    )

    with pytest.raises(
        LLMResponseError,
        match="Gemini returned an empty response."
    ):
        provider.generate(
            prompt="Example question"
        )


def test_response_whitespace_is_removed(
    provider,
    mock_client
):
    client, _ = mock_client

    client.models.generate_content.return_value = (
        SimpleNamespace(
            text="  Example response  ",
            usage_metadata=None
        )
    )

    response = provider.generate(
        prompt="Example question"
    )

    assert response.content == "Example response"


def test_request_failure(provider, mock_client):
    client, _ = mock_client

    client.models.generate_content.side_effect = (
        RuntimeError("Sensitive provider error")
    )

    with pytest.raises(LLMRequestError) as error:
        provider.generate(
            prompt="Example question"
        )

    assert str(error.value) == "Gemini request failed."


def test_response_extraction_failure(
    provider,
    mock_client
):
    client, _ = mock_client

    class InvalidResponse:

        @property
        def text(self):
            raise ValueError(
                "Unable to extract text"
            )

    client.models.generate_content.return_value = (
        InvalidResponse()
    )

    with pytest.raises(
        LLMResponseError,
        match="Unable to extract Gemini response."
    ):
        provider.generate(
            prompt="Example question"
        )


def test_close_client(settings, mock_client):
    client, _ = mock_client

    provider = GeminiProvider(settings)

    provider.close()

    client.close.assert_called_once()


def test_context_manager_closes_client(
    settings,
    mock_client
):
    client, _ = mock_client

    with GeminiProvider(settings) as provider:
        assert isinstance(provider, GeminiProvider)

    client.close.assert_called_once()


def test_context_manager_closes_client_on_error(
    settings,
    mock_client
):
    client, _ = mock_client

    with pytest.raises(ValueError):
        with GeminiProvider(settings):
            raise ValueError("Example error")

    client.close.assert_called_once()
