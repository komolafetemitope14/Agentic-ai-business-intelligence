from google import genai
from google.genai import types

from backend.app.core.config import Settings
from backend.app.services.llm.base import (
    LLMConfigurationError,
    LLMProvider,
    LLMRequestError,
    LLMResponse,
    LLMResponseError,
)
from backend.app.services.llm.error_handler import (
    classify_gemini_error,
    is_retryable_gemini_error,
)
from backend.app.services.llm.retry import RetryPolicy


class GeminiProvider(LLMProvider):
    """Google Gemini implementation of the LLM provider interface."""

    def __init__(self, settings: Settings):
        """Initialize the Gemini client using application settings."""

        api_key = (
            settings.gemini_api_key.get_secret_value().strip()
            if settings.gemini_api_key
            else ""
        )

        if not api_key or api_key == "YOUR_ACTUAL_GEMINI_API_KEY":
            raise LLMConfigurationError(
                "Gemini API key is not configured."
            )

        model = settings.gemini_model.strip()

        if not model:
            raise LLMConfigurationError(
                "Gemini model is not configured."
            )

        self._model = model

        self._retry_policy = RetryPolicy(
            max_retries=settings.llm_max_retries,
            base_delay=1.0,
            max_delay=8.0,
            jitter=0.25
        )

        try:
            self._client = genai.Client(
                api_key=api_key,
                vertexai=False,
                http_options=types.HttpOptions(
                    timeout=max(
                        1,
                        int(
                            settings.llm_timeout_seconds * 1000
                        )
                    ),
                    retry_options=types.HttpRetryOptions(
                        attempts=1
                    )
                )
            )

        except Exception:
            raise LLMConfigurationError(
                "Unable to initialize Gemini client."
            ) from None

    @property
    def provider_name(self) -> str:
        """Return the provider name."""

        return "gemini"

    @property
    def model_name(self) -> str:
        """Return the configured model name."""

        return self._model

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None
    ) -> LLMResponse:
        """Generate a standardized response using Gemini."""

        if not prompt.strip():
            raise LLMRequestError(
                "Prompt cannot be empty."
            )

        config = types.GenerateContentConfig(
            system_instruction=system_prompt
        )

        def request():
            """Execute one Gemini generation operation."""

            return self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config
            )

        try:
            response = self._retry_policy.execute(
                operation=request,
                should_retry=is_retryable_gemini_error
            )

        except Exception as exc:
            raise classify_gemini_error(exc) from None

        try:
            content = response.text

        except Exception:
            raise LLMResponseError(
                "Unable to extract Gemini response."
            ) from None

        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError(
                "Gemini returned an empty response."
            )

        try:
            usage = response.usage_metadata

            return LLMResponse(
                content=content.strip(),
                provider=self.provider_name,
                model=self.model_name,
                input_tokens=(
                    usage.prompt_token_count
                    if usage is not None
                    else None
                ),
                output_tokens=(
                    usage.candidates_token_count
                    if usage is not None
                    else None
                ),
                total_tokens=(
                    usage.total_token_count
                    if usage is not None
                    else None
                )
            )

        except Exception:
            raise LLMResponseError(
                "Unable to normalize Gemini response."
            ) from None

    def close(self) -> None:
        """Release resources associated with the Gemini client."""

        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
