from collections.abc import Callable
from contextlib import AbstractContextManager

import pandas as pd

from backend.app.schemas.agent_tools import (
    AnalysisToolArguments,
    EmptyToolArguments,
    QuestionToolArguments,
    ToolOutcome,
)

from backend.app.schemas.analysis import (
    AnalysisRequest,
)

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)

from backend.app.services.agent.tool_registry import (
    ToolRegistry,
    ToolSpec,
)

from backend.app.services.analysis import (
    AnalysisService,
)

from backend.app.services.llm.base import (
    LLMProvider,
)

from backend.app.services.llm.factory import (
    create_llm_provider,
)

from backend.app.services.schema_security import (
    SchemaSecurityService,
)

from backend.app.services.secure_database import (
    SecureDatabaseService,
)


class BusinessTools:
    """Provide approved tools for one active dataset."""

    def __init__(
        self,
        dataset_id: str,
        dataframe: pd.DataFrame,
        *,
        allow_external_ai: bool = False,
        allow_knowledge: bool = False,
        provider_factory: Callable[
            [],
            AbstractContextManager[LLMProvider],
        ] | None = None,
    ) -> None:

        self._dataset_id = dataset_id

        self._dataframe = dataframe

        self._allow_external_ai = (
            allow_external_ai
        )

        self._allow_knowledge = (
            allow_knowledge
        )

        self._provider_factory = (
            provider_factory
            if provider_factory is not None
            else create_llm_provider
        )

    def build_registry(
        self,
    ) -> ToolRegistry:

        return ToolRegistry(
            tools=(
                ToolSpec(
                    name="inspect_dataset_schema",
                    description=(
                        "Inspect the active dataset's "
                        "available columns and data types."
                    ),
                    arguments=EmptyToolArguments,
                    handler=self.inspect_dataset_schema,
                ),
                ToolSpec(
                    name="retrieve_business_knowledge",
                    description=(
                        "Retrieve relevant business "
                        "definitions and policy excerpts."
                    ),
                    arguments=QuestionToolArguments,
                    handler=(
                        self.retrieve_business_knowledge
                    ),
                ),
                ToolSpec(
                    name="analyze_dataset",
                    description=(
                        "Analyze a natural language "
                        "question using validated SQL "
                        "and the active dataset."
                    ),
                    arguments=AnalysisToolArguments,
                    handler=self.analyze_dataset,
                ),
            ),
        )

    def inspect_dataset_schema(
        self,
        arguments: EmptyToolArguments,
    ) -> ToolOutcome:

        with SecureDatabaseService(
            self._dataframe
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

        SchemaSecurityService().validate_schema(
            schema
        )

        return ToolOutcome(
            status="success",
            message=(
                "Dataset schema retrieved successfully."
            ),
            data={
                "dataset_id": self._dataset_id,
                "row_count": len(self._dataframe),
                "schema": schema.model_dump(
                    mode="json"
                ),
            },
        )

    def retrieve_business_knowledge(
        self,
        arguments: QuestionToolArguments,
    ) -> ToolOutcome:

        if not self._allow_knowledge:

            return ToolOutcome(
                status="error",
                message=(
                    "Business knowledge access "
                    "has not been enabled."
                ),
                error_code="knowledge_disabled",
            )

        from backend.app.services.rag.runtime import (
            KnowledgeRuntimeError,
            retrieve_knowledge,
        )

        try:

            context = retrieve_knowledge(
                arguments.question
            )

        except KnowledgeRuntimeError:

            return ToolOutcome(
                status="error",
                message=(
                    "Business knowledge is unavailable."
                ),
                error_code="knowledge_unavailable",
            )

        if (
            context.status != "available"
            or not context.sources
        ):

            return ToolOutcome(
                status="clarification_required",
                message=(
                    "No relevant business knowledge "
                    "was found."
                ),
                data={
                    "sources": [],
                },
            )

        return ToolOutcome(
            status="success",
            message=(
                "Business knowledge retrieved successfully."
            ),
            data={
                "status": context.status,
                "sources": [
                    source.model_dump(
                        mode="json"
                    )
                    for source in context.sources
                ],
                "retrieval_latency_ms": (
                    context.latency_ms
                ),
            },
        )

    def analyze_dataset(
        self,
        arguments: AnalysisToolArguments,
    ) -> ToolOutcome:

        if not self._allow_external_ai:

            return ToolOutcome(
                status="error",
                message=(
                    "External AI processing "
                    "has not been authorized."
                ),
                error_code="external_ai_disabled",
            )

        if (
            arguments.use_knowledge
            and not self._allow_knowledge
        ):

            return ToolOutcome(
                status="error",
                message=(
                    "Business knowledge access "
                    "has not been enabled."
                ),
                error_code="knowledge_disabled",
            )

        request = AnalysisRequest(
            question=arguments.question,
            include_examples=(
                arguments.include_examples
            ),
            use_knowledge=(
                arguments.use_knowledge
            ),
        )

        with self._provider_factory() as provider:

            service = AnalysisService(
                provider
            )

            result = service.analyze(
                dataset_id=self._dataset_id,
                request=request,
                dataframe=self._dataframe,
            )

        return ToolOutcome(
            status=result.status,
            message=result.message,
            data=result.model_dump(
                mode="json"
            ),
        )
