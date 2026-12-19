import re

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import (
    Field,
    SecretStr,
    field_validator,
)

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
        hide_input_in_errors=True,
    )

    # Application configuration

    app_name: str = (
        "Agentic AI Business Intelligence Platform"
    )

    app_version: str = "0.1.0"

    app_environment: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    # API security configuration

    api_allowed_hosts: list[str] = Field(
        default_factory=lambda: [
            "localhost",
            "127.0.0.1",
            "testserver",
        ],
        min_length=1,
        max_length=30,
    )

    api_docs_enabled: bool = True

    @field_validator("api_allowed_hosts")
    @classmethod
    def validate_allowed_hosts(
        cls,
        hosts: list[str],
    ) -> list[str]:
        """Permit explicit DNS names and IPv4 hosts."""

        normalized_hosts = []

        label_pattern = re.compile(
            r"[a-z0-9]"
            r"(?:[a-z0-9-]{0,61}[a-z0-9])?"
        )

        for host in hosts:

            normalized = host.strip().lower()

            if not normalized or len(normalized) > 253:
                raise ValueError(
                    "Invalid allowed hostname."
                )

            if any(
                not label_pattern.fullmatch(label)
                for label in normalized.split(".")
            ):
                raise ValueError(
                    "Allowed hosts must be explicit "
                    "hostnames without schemes, "
                    "ports, paths or wildcards."
                )

            if normalized not in normalized_hosts:
                normalized_hosts.append(normalized)

        return normalized_hosts

    # LLM provider configuration

    llm_provider: Literal[
        "gemini",
        "openai",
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
        le=120,
    )

    llm_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    # RAG embedding configuration

    embedding_model: Literal[
        "sentence-transformers/all-MiniLM-L6-v2"
    ] = "sentence-transformers/all-MiniLM-L6-v2"

    embedding_device: Literal[
        "auto",
        "cpu",
        "cuda",
    ] = "auto"

    embedding_batch_size: int = Field(
        default=16,
        ge=1,
        le=128,
    )

    embedding_dimensions: int = Field(
        default=384,
        ge=384,
        le=384,
    )

    embedding_local_files_only: bool = True

    # Vector database configuration

    qdrant_collection_name: str = Field(
        default="business_knowledge_v1",
        min_length=1,
        max_length=100,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    qdrant_storage_path: Path = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "qdrant"
    )

    # Semantic retrieval configuration

    retrieval_top_k: int = Field(
        default=3,
        ge=1,
        le=20,
    )

    retrieval_score_threshold: float = Field(
        default=0.25,
        ge=0.0,
        le=1.0,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()
