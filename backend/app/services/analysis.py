from time import perf_counter

import pandas as pd

from backend.app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResponse,
)
from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)
from backend.app.services.explanation import (
    ExplanationService,
)
from backend.app.services.llm.base import (
    LLMProvider,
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


class AnalysisService:
    """Coordinate the complete AI analytics workflow."""

    def __init__(
        self,
        provider: LLMProvider,
    ) -> None:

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

        generation = (
            self._generation.generate_with_metadata(
                question=request.question,
                schema=schema,
                include_examples=(
                    request.include_examples
                ),
            )
        )

        candidate = generation.response

        if not candidate.is_success:

            return AnalysisResponse(
                dataset_id=dataset_id,
                question=request.question,
                status=candidate.status,
                message=candidate.explanation,
                generation_metadata=(
                    generation.metadata
                ),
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

        explanation = self._explanation.explain(
            question=request.question,
            sql=sql,
            result=execution,
        )

        return AnalysisResponse(
            dataset_id=dataset_id,
            question=request.question,
            status="success",
            message="Analysis completed successfully.",
            sql=sql,
            execution=execution,
            explanation=explanation,
            generation_metadata=(
                generation.metadata
            ),
            total_latency_ms=self._elapsed_ms(
                started
            ),
        )
