from time import perf_counter

import pandas as pd

from backend.app.schemas.analysis import (
    AnalysisKnowledge,
    AnalysisRequest,
    AnalysisResponse,
)

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)

from backend.app.schemas.explanation import (
    BusinessExplanation,
)

from backend.app.services.explanation import (
    ExplanationService,
)

from backend.app.services.llm.base import (
    LLMProvider,
    LLMResponse,
)

from backend.app.services.schema_security import (
    SchemaSecurityService,
)

from backend.app.services.schema_context import (
    SchemaContextService,
)

from backend.app.services.secure_database import (
    SecureDatabaseService,
)

from backend.app.services.sql_execution import (
    SQLExecutionService,
)

from backend.app.services.sql_generation import (
    SQLGenerationService,
)


class AnalysisPreparationError(Exception):
    """Represent dataset preparation failures."""


class PromptMeasuringProvider(LLMProvider):
    """Measure the actual prompts sent to the AI provider."""

    def __init__(
        self,
        provider: LLMProvider,
    ) -> None:

        self._provider = provider
        self.prompt_characters = 0

    @property
    def provider_name(self) -> str:
        return self._provider.provider_name

    @property
    def model_name(self) -> str:
        return self._provider.model_name

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
    ) -> LLMResponse:

        self.prompt_characters = (
            len(prompt)
            + len(system_prompt or "")
        )

        return self._provider.generate(
            prompt=prompt,
            system_prompt=system_prompt,
        )

    def close(self) -> None:
        """The caller owns the underlying provider."""
        pass


class AnalysisService:
    """Coordinate SQL analytics and business knowledge."""

    def __init__(
        self,
        provider: LLMProvider,
    ) -> None:

        self._provider = provider

        self._generation = SQLGenerationService(
            provider
        )

        self._execution = SQLExecutionService()

        self._explanation = ExplanationService(
            provider
        )

        self._schema_security = (
            SchemaSecurityService()
        )

        self._schema_context = (
            SchemaContextService()
        )

    def _prepare_schema(
        self,
        dataframe: pd.DataFrame,
    ) -> DatabaseSchema:

        try:

            with SecureDatabaseService(
                dataframe
            ) as database:

                columns = database.get_table_schema(
                    "sales"
                )

                schema = DatabaseSchema(
                    tables=(
                        TableSchema(
                            table_name="sales",
                            columns=tuple(
                                ColumnSchema.model_validate(
                                    column
                                )
                                for column in columns
                            ),
                        ),
                    ),
                )

            self._schema_security.validate_schema(
                schema
            )

            self._schema_context.build_context(
                schema
            )

            return schema

        except Exception:

            raise AnalysisPreparationError(
                "Unable to prepare the dataset "
                "for AI analysis."
            ) from None

    @staticmethod
    def _elapsed_ms(started: float) -> float:

        return round(
            (perf_counter() - started) * 1000,
            3,
        )

    def analyze(
        self,
        dataset_id: str,
        request: AnalysisRequest,
        dataframe: pd.DataFrame,
    ) -> AnalysisResponse:

        started = perf_counter()

        schema = self._prepare_schema(
            dataframe
        )

        knowledge = AnalysisKnowledge()

        context = None

        measuring_provider = None

        generation_service = self._generation

        explanation_service = self._explanation

        if request.use_knowledge:

            from backend.app.services.rag.runtime import (
                KnowledgeRuntimeError,
                retrieve_knowledge,
            )

            from backend.app.services.rag.knowledge_provider import (
                KnowledgeAwareProvider,
            )

            retrieval_started = perf_counter()

            try:

                context = retrieve_knowledge(
                    request.question
                )

                has_knowledge = (
                    context.status == "available"
                    and bool(context.sources)
                )

                knowledge = AnalysisKnowledge(
                    status=(
                        "available"
                        if has_knowledge
                        else "no_matches"
                    ),
                    sources=(
                        context.sources
                        if has_knowledge
                        else ()
                    ),
                    latency_ms=self._elapsed_ms(
                        retrieval_started
                    ),
                )

            except KnowledgeRuntimeError:

                knowledge = AnalysisKnowledge(
                    status="unavailable",
                    latency_ms=self._elapsed_ms(
                        retrieval_started
                    ),
                )

            if knowledge.status != "available":

                message = (
                    "No relevant business knowledge "
                    "was found. Update the knowledge "
                    "base or retry without knowledge."
                )

                if knowledge.status == "unavailable":
                    message = (
                        "The business knowledge service "
                        "is unavailable. Retry later "
                        "or continue without knowledge."
                    )

                return AnalysisResponse(
                    dataset_id=dataset_id,
                    question=request.question,
                    status="clarification_required",
                    message=message,
                    generation_metadata=None,
                    knowledge=knowledge,
                    total_latency_ms=self._elapsed_ms(
                        started
                    ),
                )

            measuring_provider = PromptMeasuringProvider(
                self._provider
            )

            provider = KnowledgeAwareProvider(
                provider=measuring_provider,
                knowledge=context,
            )

            generation_service = (
                SQLGenerationService(provider)
            )

            explanation_service = (
                ExplanationService(provider)
            )

        generation = (
            generation_service.generate_with_metadata(
                question=request.question,
                schema=schema,
                include_examples=(
                    request.include_examples
                ),
            )
        )

        metadata = generation.metadata

        if measuring_provider is not None:

            metadata = metadata.model_copy(
                update={
                    "prompt_version": "1.2.0",
                    "prompt_characters": (
                        measuring_provider.prompt_characters
                    ),
                }
            )

        candidate = generation.response

        if not candidate.is_success:

            return AnalysisResponse(
                dataset_id=dataset_id,
                question=request.question,
                status=candidate.status,
                message=candidate.explanation,
                generation_metadata=metadata,
                knowledge=knowledge,
                total_latency_ms=self._elapsed_ms(
                    started
                ),
            )

        sql = candidate.sql

        if sql is None:

            raise RuntimeError(
                "Successful generation returned no SQL."
            )

        execution = self._execution.execute(
            sql=sql,
            dataframe=dataframe,
        )

        explanation = explanation_service.explain(
            question=request.question,
            sql=sql,
            result=execution,
        )

        if context is not None and context.sources:

            from backend.app.services.rag.knowledge_provider import (
                resolve_citations,
            )

            if explanation.status == "success":

                content = explanation.explanation

                citation_text = "\n".join(
                    (
                        content.summary,
                        *content.insights,
                        *content.limitations,
                    )
                )

                try:

                    citations = resolve_citations(
                        citation_text,
                        context,
                    )

                    knowledge = knowledge.model_copy(
                        update={
                            "citations": citations,
                            "citation_status": (
                                "resolved"
                                if citations
                                else "not_cited"
                            ),
                        }
                    )

                except ValueError:

                    knowledge = knowledge.model_copy(
                        update={
                            "citation_status": "invalid",
                        }
                    )

                    limitations = (
                        "The AI explanation contained "
                        "an invalid knowledge citation.",
                    )

                    if explanation.partial_results:

                        limitations += (
                            "Only partial query results "
                            "are available.",
                        )

                    explanation = explanation.model_copy(
                        update={
                            "status": "fallback",
                            "explanation": BusinessExplanation(
                                summary=(
                                    "The database query "
                                    "completed successfully. "
                                    "Review the returned "
                                    "results below."
                                ),
                                limitations=limitations,
                            ),
                        }
                    )

        return AnalysisResponse(
            dataset_id=dataset_id,
            question=request.question,
            status="success",
            message="Analysis completed successfully.",
            sql=sql,
            execution=execution,
            explanation=explanation,
            generation_metadata=metadata,
            knowledge=knowledge,
            total_latency_ms=self._elapsed_ms(
                started
            ),
        )
