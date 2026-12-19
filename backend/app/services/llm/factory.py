from backend.app.core.config import (
    Settings,
    get_settings,
)
from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMProvider,
)
from backend.app.services.llm.gemini import (
    GeminiProvider,
)


def create_llm_provider(
    settings: Settings | None = None
) -> LLMProvider:
    """Create an LLM provider using application configuration."""

    if settings is None:
        settings = get_settings()

    provider_name = settings.llm_provider

    if provider_name == "gemini":
        return GeminiProvider(settings)

    if provider_name == "openai":
        raise LLMConfigurationError(
            "OpenAI provider is not implemented yet."
        )

    raise LLMConfigurationError(
        "Unsupported LLM provider."
    )
