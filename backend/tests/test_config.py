import os

import pytest
from pydantic import ValidationError

from backend.app.core import config
from backend.app.core.config import (
    Settings,
    get_settings,
)


@pytest.fixture(autouse=True)
def isolate_configuration(monkeypatch):
    """Isolate tests from local environment configuration."""

    field_names = {
        name.lower()
        for name in Settings.model_fields
    }

    for name in list(os.environ):
        if name.lower() in field_names:
            monkeypatch.delenv(
                name,
                raising=False
            )

    get_settings.cache_clear()

    yield

    get_settings.cache_clear()


def test_default_application_settings():
    """Verify default application configuration."""

    settings = Settings(_env_file=None)

    assert settings.app_name == (
        "Agentic AI Business Intelligence Platform"
    )

    assert settings.app_version == "0.1.0"
    assert settings.app_environment == "development"


def test_default_llm_provider():
    """Verify Gemini is the default LLM provider."""

    settings = Settings(_env_file=None)

    assert settings.llm_provider == "gemini"


def test_default_llm_request_settings():
    """Verify default timeout and retry settings."""

    settings = Settings(_env_file=None)

    assert settings.llm_timeout_seconds == 30.0
    assert settings.llm_max_retries == 2


def test_api_keys_are_optional():
    """Verify configuration works without API credentials."""

    settings = Settings(_env_file=None)

    assert settings.gemini_api_key is None
    assert settings.openai_api_key is None


def test_default_model_configuration():
    """Verify models remain unconfigured by default."""

    settings = Settings(_env_file=None)

    assert settings.gemini_model == ""
    assert settings.openai_model == ""


@pytest.mark.parametrize(
    "provider",
    ["gemini", "openai"]
)
def test_supported_llm_providers(
    monkeypatch,
    provider
):
    """Verify supported providers can be selected."""

    monkeypatch.setenv(
        "LLM_PROVIDER",
        provider
    )

    settings = Settings(_env_file=None)

    assert settings.llm_provider == provider


def test_invalid_llm_provider(monkeypatch):
    """Reject unsupported LLM providers."""

    monkeypatch.setenv(
        "LLM_PROVIDER",
        "unsupported-provider"
    )

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "environment",
    ["development", "testing", "production"]
)
def test_supported_application_environments(
    monkeypatch,
    environment
):
    """Verify supported application environments."""

    monkeypatch.setenv(
        "APP_ENVIRONMENT",
        environment
    )

    settings = Settings(_env_file=None)

    assert settings.app_environment == environment


def test_invalid_application_environment(
    monkeypatch
):
    """Reject unsupported application environments."""

    monkeypatch.setenv(
        "APP_ENVIRONMENT",
        "invalid-environment"
    )

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_load_settings_from_env_file(tmp_path):
    """Load configuration from a temporary env file."""

    env_file = tmp_path / ".env"

    env_file.write_text(
        "APP_ENVIRONMENT=testing\n"
        "LLM_PROVIDER=gemini\n"
        "GEMINI_API_KEY=test-gemini-key\n"
        "GEMINI_MODEL=test-gemini-model\n"
        "LLM_TIMEOUT_SECONDS=45\n"
        "LLM_MAX_RETRIES=3\n",
        encoding="utf-8"
    )

    settings = Settings(
        _env_file=env_file
    )

    assert settings.app_environment == "testing"
    assert settings.llm_provider == "gemini"
    assert settings.gemini_model == "test-gemini-model"

    assert (
        settings.gemini_api_key.get_secret_value()
        == "test-gemini-key"
    )

    assert settings.llm_timeout_seconds == 45.0
    assert settings.llm_max_retries == 3


def test_environment_variables_override_env_file(
    monkeypatch,
    tmp_path
):
    """Environment variables take precedence over env files."""

    env_file = tmp_path / ".env"

    env_file.write_text(
        "LLM_PROVIDER=gemini\n",
        encoding="utf-8"
    )

    monkeypatch.setenv(
        "LLM_PROVIDER",
        "openai"
    )

    settings = Settings(
        _env_file=env_file
    )

    assert settings.llm_provider == "openai"


def test_gemini_api_key_is_masked(monkeypatch):
    """Prevent accidental display of Gemini credentials."""

    secret = "test-private-gemini-key"

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        secret
    )

    settings = Settings(_env_file=None)

    assert (
        settings.gemini_api_key.get_secret_value()
        == secret
    )

    assert secret not in str(
        settings.gemini_api_key
    )

    assert secret not in repr(settings)


def test_openai_api_key_is_masked(monkeypatch):
    """Prevent accidental display of OpenAI credentials."""

    secret = "test-private-openai-key"

    monkeypatch.setenv(
        "OPENAI_API_KEY",
        secret
    )

    settings = Settings(_env_file=None)

    assert (
        settings.openai_api_key.get_secret_value()
        == secret
    )

    assert secret not in str(
        settings.openai_api_key
    )

    assert secret not in repr(settings)


@pytest.mark.parametrize(
    "timeout",
    ["0", "-1", "121", "invalid"]
)
def test_invalid_llm_timeout(
    monkeypatch,
    timeout
):
    """Reject invalid LLM request timeouts."""

    monkeypatch.setenv(
        "LLM_TIMEOUT_SECONDS",
        timeout
    )

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "retries",
    ["-1", "6", "invalid"]
)
def test_invalid_llm_retries(
    monkeypatch,
    retries
):
    """Reject invalid LLM retry settings."""

    monkeypatch.setenv(
        "LLM_MAX_RETRIES",
        retries
    )

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_valid_llm_request_settings(monkeypatch):
    """Accept valid custom timeout and retry settings."""

    monkeypatch.setenv(
        "LLM_TIMEOUT_SECONDS",
        "60"
    )

    monkeypatch.setenv(
        "LLM_MAX_RETRIES",
        "4"
    )

    settings = Settings(_env_file=None)

    assert settings.llm_timeout_seconds == 60.0
    assert settings.llm_max_retries == 4


def test_unknown_environment_file_fields_are_ignored(
    tmp_path
):
    """Allow unrelated configuration fields."""

    env_file = tmp_path / ".env"

    env_file.write_text(
        "LLM_PROVIDER=gemini\n"
        "UNRELATED_SETTING=example\n",
        encoding="utf-8"
    )

    settings = Settings(
        _env_file=env_file
    )

    assert settings.llm_provider == "gemini"


def test_settings_are_cached(monkeypatch):
    """Verify repeated requests reuse one settings instance."""

    monkeypatch.setattr(
        config,
        "Settings",
        lambda: Settings(_env_file=None)
    )

    first = get_settings()
    second = get_settings()

    assert first is second

    cache_info = get_settings.cache_info()

    assert cache_info.hits == 1
    assert cache_info.misses == 1
    assert cache_info.currsize == 1


def test_settings_cache_can_be_cleared(monkeypatch):
    """Verify configuration can be reloaded after cache clearing."""

    monkeypatch.setattr(
        config,
        "Settings",
        lambda: Settings(_env_file=None)
    )

    first = get_settings()

    get_settings.cache_clear()

    second = get_settings()

    assert first is not second
