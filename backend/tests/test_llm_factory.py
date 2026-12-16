from unittest.mock import MagicMock

import pytest

from backend.app.core.config import Settings
from backend.app.services.llm import factory
from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMProvider,
)
from backend.app.services.llm.factory import (
    create_llm_provider,
)
from backend.app.services.llm.gemini import (
    GeminiProvider,
)


@pytest.fixture
def settings():
    """Create isolated Gemini settings for testing."""

    return Settings(
        _env_file=None,
        llm_provider="gemini",
        gemini_api_key="test-gemini-key",
        gemini_model="test-gemini-model",
        llm_timeout_seconds=30,
        llm_max_retries=2
    )


@pytest.fixture
def mock_provider(monkeypatch):
    """Replace GeminiProvider with a simulated constructor."""

    instance = MagicMock(
        spec=GeminiProvider
    )

    instance.provider_name = "gemini"
    instance.model_name = "test-gemini-model"

    constructor = MagicMock(
        return_value=instance
    )

    monkeypatch.setattr(
        factory,
        "GeminiProvider",
        constructor
    )

    return instance, constructor


def test_create_gemini_provider(
    settings,
    mock_provider
):
    instance, constructor = mock_provider

    provider = create_llm_provider(settings)

    assert provider is instance

    constructor.assert_called_once_with(
        settings
    )


def test_factory_returns_provider_interface(
    settings,
    mock_provider
):
    provider = create_llm_provider(settings)

    assert isinstance(
        provider,
        LLMProvider
    )


def test_factory_returns_correct_provider_name(
    settings,
    mock_provider
):
    provider = create_llm_provider(settings)

    assert provider.provider_name == "gemini"


def test_factory_returns_correct_model_name(
    settings,
    mock_provider
):
    provider = create_llm_provider(settings)

    assert provider.model_name == (
        "test-gemini-model"
    )


def test_factory_loads_default_settings(
    settings,
    mock_provider,
    monkeypatch
):
    instance, constructor = mock_provider

    settings_loader = MagicMock(
        return_value=settings
    )

    monkeypatch.setattr(
        factory,
        "get_settings",
        settings_loader
    )

    provider = create_llm_provider()

    assert provider is instance

    settings_loader.assert_called_once_with()

    constructor.assert_called_once_with(
        settings
    )


def test_explicit_settings_bypass_default_loader(
    settings,
    mock_provider,
    monkeypatch
):
    settings_loader = MagicMock()

    monkeypatch.setattr(
        factory,
        "get_settings",
        settings_loader
    )

    create_llm_provider(settings)

    settings_loader.assert_not_called()


def test_openai_provider_not_implemented(
    settings,
    mock_provider
):
    openai_settings = settings.model_copy(
        update={
            "llm_provider": "openai"
        }
    )

    with pytest.raises(
        LLMConfigurationError,
        match="OpenAI provider is not implemented yet."
    ):
        create_llm_provider(openai_settings)

    _, constructor = mock_provider

    constructor.assert_not_called()


def test_unsupported_provider(
    settings,
    mock_provider
):
    invalid_settings = settings.model_copy(
        update={
            "llm_provider": "unsupported"
        }
    )

    with pytest.raises(
        LLMConfigurationError,
        match="Unsupported LLM provider."
    ):
        create_llm_provider(invalid_settings)

    _, constructor = mock_provider

    constructor.assert_not_called()


def test_factory_propagates_configuration_error(
    settings,
    mock_provider
):
    _, constructor = mock_provider

    constructor.side_effect = (
        LLMConfigurationError(
            "Gemini API key is not configured."
        )
    )

    with pytest.raises(
        LLMConfigurationError,
        match="Gemini API key is not configured."
    ):
        create_llm_provider(settings)


def test_factory_creates_new_provider_instances(
    settings,
    mock_provider
):
    _, constructor = mock_provider

    first_instance = MagicMock(
        spec=GeminiProvider
    )

    second_instance = MagicMock(
        spec=GeminiProvider
    )

    constructor.side_effect = [
        first_instance,
        second_instance
    ]

    first = create_llm_provider(settings)
    second = create_llm_provider(settings)

    assert first is first_instance
    assert second is second_instance
    assert first is not second

    assert constructor.call_count == 2
