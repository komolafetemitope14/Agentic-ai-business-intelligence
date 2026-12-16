from dataclasses import FrozenInstanceError

import pytest

from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMError,
    LLMProvider,
    LLMRateLimitError,
    LLMRequestError,
    LLMResponse,
    LLMResponseError,
    LLMTimeoutError,
)


class MockLLMProvider(LLMProvider):
    """Simulated LLM provider for local testing."""

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return "mock-model"

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None
    ) -> LLMResponse:

        return LLMResponse(
            content="SELECT SUM(revenue) FROM sales;",
            provider=self.provider_name,
            model=self.model_name,
            input_tokens=100,
            output_tokens=10,
            total_tokens=110
        )


def test_abstract_provider_cannot_be_instantiated():
    """Prevent direct instantiation of the abstract provider."""

    with pytest.raises(TypeError):
        LLMProvider()


def test_incomplete_provider_cannot_be_instantiated():
    """Reject providers that do not implement the full contract."""

    class IncompleteProvider(LLMProvider):
        pass

    with pytest.raises(TypeError):
        IncompleteProvider()


def test_concrete_provider_implements_interface():
    """Verify a complete provider implements the interface."""

    provider = MockLLMProvider()

    assert isinstance(provider, LLMProvider)


def test_provider_name():
    """Verify the provider exposes its name."""

    provider = MockLLMProvider()

    assert provider.provider_name == "mock"


def test_model_name():
    """Verify the provider exposes its model name."""

    provider = MockLLMProvider()

    assert provider.model_name == "mock-model"


def test_generate_returns_standardized_response():
    """Verify providers return standardized responses."""

    provider = MockLLMProvider()

    response = provider.generate(
        prompt="What is our total revenue?"
    )

    assert isinstance(response, LLMResponse)

    assert response.content == (
        "SELECT SUM(revenue) FROM sales;"
    )

    assert response.provider == "mock"
    assert response.model == "mock-model"


def test_generate_accepts_system_prompt():
    """Verify providers accept an optional system prompt."""

    provider = MockLLMProvider()

    response = provider.generate(
        prompt="What is our total revenue?",
        system_prompt="You are a business analyst."
    )

    assert isinstance(response, LLMResponse)


def test_response_token_usage():
    """Verify standardized token usage information."""

    provider = MockLLMProvider()

    response = provider.generate(
        prompt="Calculate total revenue."
    )

    assert response.input_tokens == 100
    assert response.output_tokens == 10
    assert response.total_tokens == 110


def test_response_token_usage_is_optional():
    """Allow providers to omit unavailable token information."""

    response = LLMResponse(
        content="Example response",
        provider="mock",
        model="mock-model"
    )

    assert response.input_tokens is None
    assert response.output_tokens is None
    assert response.total_tokens is None


def test_response_is_immutable():
    """Prevent reassignment of response attributes."""

    response = LLMResponse(
        content="Original response",
        provider="mock",
        model="mock-model"
    )

    with pytest.raises(FrozenInstanceError):
        response.content = "Modified response"


@pytest.mark.parametrize(
    "error_class",
    [
        LLMConfigurationError,
        LLMRequestError,
        LLMResponseError,
        LLMRateLimitError,
        LLMTimeoutError,
    ]
)
def test_llm_exception_hierarchy(error_class):
    """Verify all provider exceptions inherit from LLMError."""

    assert issubclass(
        error_class,
        LLMError
    )


@pytest.mark.parametrize(
    "error_class",
    [
        LLMRateLimitError,
        LLMTimeoutError,
    ]
)
def test_request_exception_hierarchy(error_class):
    """Verify request-specific exception inheritance."""

    assert issubclass(
        error_class,
        LLMRequestError
    )


def test_llm_error_can_be_caught_generically():
    """Verify application code can catch provider errors."""

    with pytest.raises(LLMError):
        raise LLMRateLimitError(
            "Request limit exceeded."
        )
