"""Orchestrate AI-powered SQL candidate generation."""

from time import perf_counter

from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.generation_metadata import (
    GenerationMetadata,
    SQLGenerationResult,
)
from backend.app.schemas.sql_generation import (
    SQLGenerationResponse,
)
from backend.app.services.llm.base import (
    LLMProvider,
    LLMResponse,
)
from backend.app.services.prompt_preparation import (
    PreparedPrompt,
    PromptPreparationService,
)
from backend.app.services.sql_generation_errors import (
    SQLGenerationErrorHandler,
)
from backend.app.services.sql_response_parser import (
    SQLResponseParser,
)


class SQLGenerationService:
    """Generate structured SQL candidates from business questions.

    Generated SQL remains untrusted and must undergo independent
    security validation before execution.

    The caller owns the lifecycle of the injected LLM provider.
    """

    def __init__(
        self,
        provider: LLMProvider,
        prompt_preparation: PromptPreparationService | None = None,
        response_parser: SQLResponseParser | None = None,
    ):
        """Initialize the generation service dependencies."""

        self._provider = provider

        self._prompt_preparation = (
            prompt_preparation
            if prompt_preparation is not None
            else PromptPreparationService()
        )

        self._response_parser = (
            response_parser
            if response_parser is not None
            else SQLResponseParser()
        )

    def _generate_candidate(
        self,
        question: str,
        schema: DatabaseSchema,
        *,
        include_examples: bool,
    ) -> tuple[
        SQLGenerationResponse,
        PreparedPrompt,
        LLMResponse,
        float,
        float,
    ]:
        """Run the shared generation workflow."""

        generation_started = perf_counter()

        prepared = self._prompt_preparation.prepare(
            question=question,
            schema=schema,
            include_examples=include_examples,
        )

        provider_started = perf_counter()

        llm_response = self._provider.generate(
            prompt=prepared.prompt.user_prompt,
            system_prompt=prepared.prompt.system_prompt,
        )

        provider_latency_ms = (
            perf_counter() - provider_started
        ) * 1000

        response = self._response_parser.parse(
            llm_response.content
        )

        generation_latency_ms = (
            perf_counter() - generation_started
        ) * 1000

        return (
            response,
            prepared,
            llm_response,
            provider_latency_ms,
            generation_latency_ms,
        )

    def generate(
        self,
        question: str,
        schema: DatabaseSchema,
        *,
        include_examples: bool = False,
    ) -> SQLGenerationResponse:
        """Generate and structurally validate an SQL candidate."""

        response, _, _, _, _ = self._generate_candidate(
            question=question,
            schema=schema,
            include_examples=include_examples,
        )

        return response

    def generate_with_error_handling(
        self,
        question: str,
        schema: DatabaseSchema,
        *,
        include_examples: bool = False,
    ) -> SQLGenerationResponse:
        """Generate SQL with a normalized application error contract."""

        try:
            return self.generate(
                question=question,
                schema=schema,
                include_examples=include_examples,
            )

        except SQLGenerationErrorHandler.HANDLED_EXCEPTIONS as error:
            raise SQLGenerationErrorHandler.classify(
                error
            ) from None

    def generate_with_metadata(
        self,
        question: str,
        schema: DatabaseSchema,
        *,
        include_examples: bool = False,
    ) -> SQLGenerationResult:
        """Generate SQL and collect operational metadata."""

        try:
            (
                response,
                prepared,
                llm_response,
                provider_latency_ms,
                generation_latency_ms,
            ) = self._generate_candidate(
                question=question,
                schema=schema,
                include_examples=include_examples,
            )

        except SQLGenerationErrorHandler.HANDLED_EXCEPTIONS as error:
            raise SQLGenerationErrorHandler.classify(
                error
            ) from None

        metadata = GenerationMetadata(
            provider=llm_response.provider,
            model=llm_response.model,
            input_tokens=llm_response.input_tokens,
            output_tokens=llm_response.output_tokens,
            total_tokens=llm_response.total_tokens,
            provider_latency_ms=provider_latency_ms,
            generation_latency_ms=generation_latency_ms,
            prompt_version=prepared.prompt.version,
            prompt_strategy=(
                "few_shot"
                if include_examples
                else "zero_shot"
            ),
            prompt_characters=(
                prepared.prompt.total_characters
            ),
            security_signals=tuple(
                signal.value
                for signal in prepared.security.signals
            ),
        )

        return SQLGenerationResult(
            response=response,
            metadata=metadata,
        )
