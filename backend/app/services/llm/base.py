from abc import ABC, abstractmethod
from dataclasses import dataclass


class LLMError(Exception):
    """Base exception for LLM operations."""


class LLMConfigurationError(LLMError):
    """Raised when LLM configuration is invalid."""


class LLMRequestError(LLMError):
    """Raised when an LLM request fails."""


class LLMResponseError(LLMError):
    """Raised when an LLM returns an invalid response."""


class LLMRateLimitError(LLMRequestError):
    """Raised when an LLM provider rate limit is exceeded."""


class LLMTimeoutError(LLMRequestError):
    """Raised when an LLM request times out."""


@dataclass(frozen=True)
class LLMResponse:
    """Standardized response returned by an LLM provider."""

    content: str

    provider: str

    model: str

    input_tokens: int | None = None

    output_tokens: int | None = None

    total_tokens: int | None = None


class LLMProvider(ABC):
    """Abstract interface for large language model providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the name of the LLM provider."""

        raise NotImplementedError

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Return the configured model name."""

        raise NotImplementedError

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None
    ) -> LLMResponse:
        """Generate a response from the configured language model."""

        raise NotImplementedError
