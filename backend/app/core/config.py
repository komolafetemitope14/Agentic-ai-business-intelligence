from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Centralized application configuration."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True
    )

    # Application configuration

    app_name: str = (
        "Agentic AI Business Intelligence Platform"
    )

    app_version: str = "0.1.0"

    app_environment: Literal[
        "development",
        "testing",
        "production"
    ] = "development"

    # LLM provider configuration

    llm_provider: Literal[
        "gemini",
        "openai"
    ] = "gemini"

    # Google Gemini configuration

    gemini_api_key: SecretStr | None = None

    gemini_model: str = ""

    # OpenAI configuration

    openai_api_key: SecretStr | None = None

    openai_model: str = ""

    # Shared LLM request configuration

    llm_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        le=120
    )

    llm_max_retries: int = Field(
        default=2,
        ge=0,
        le=5
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()
