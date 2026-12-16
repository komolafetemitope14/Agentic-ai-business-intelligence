import json

from time import perf_counter

from pydantic import ValidationError

from backend.app.prompts.explanation import (
    EXPLANATION_SYSTEM_PROMPT,
)
from backend.app.schemas.explanation import (
    BusinessExplanation,
    ExplanationResult,
)
from backend.app.schemas.sql_execution import (
    SQLExecutionResult,
)
from backend.app.services.llm.base import (
    LLMError,
    LLMProvider,
)
from backend.app.services.question_validation import (
    QuestionValidationService,
)


class ExplanationService:
    """Generate business explanations from SQL results."""

    MAX_CONTEXT_ROWS = 50

    MAX_CONTEXT_CHARACTERS = 24000

    MAX_RESPONSE_CHARACTERS = 12000

    def __init__(
        self,
        provider: LLMProvider,
    ) -> None:

        self._provider = provider

        self._question_validator = (
            QuestionValidationService()
        )

    @staticmethod
    def _reject_duplicate_keys(pairs):

        result = {}

        for key, value in pairs:

            if key in result:
                raise ValueError(
                    "Duplicate JSON key."
                )

            result[key] = value

        return result

    @staticmethod
    def _reject_invalid_constant(value):

        raise ValueError(
            "Invalid JSON constant."
        )

    def _build_context(
        self,
        question: str,
        sql: str,
        result: SQLExecutionResult,
    ) -> tuple[str, bool]:

        rows = list(
            result.rows[:self.MAX_CONTEXT_ROWS]
        )

        while True:

            partial_results = (
                result.truncated
                or len(rows) < result.row_count
            )

            payload = {
                "business_question": question,
                "executed_sql": sql,
                "columns": result.columns,
                "rows": rows,
                "returned_row_count": result.row_count,
                "supplied_row_count": len(rows),
                "partial_results": partial_results,
            }

            context = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )

            if (
                len(context)
                <= self.MAX_CONTEXT_CHARACTERS
            ):
                return context, partial_results

            if not rows:
                raise ValueError(
                    "Explanation context is too large."
                )

            rows.pop()

    def _parse_response(
        self,
        content: str,
    ) -> BusinessExplanation:

        if (
            not isinstance(content, str)
            or not content.strip()
            or len(content)
            > self.MAX_RESPONSE_CHARACTERS
        ):
            raise ValueError(
                "Invalid explanation response."
            )

        payload = json.loads(
            content,
            object_pairs_hook=(
                self._reject_duplicate_keys
            ),
            parse_constant=(
                self._reject_invalid_constant
            ),
        )

        if not isinstance(payload, dict):
            raise ValueError(
                "Expected a JSON object."
            )

        if set(payload) != {
            "summary",
            "insights",
            "limitations",
        }:
            raise ValueError(
                "Unexpected explanation fields."
            )

        summary = payload["summary"]

        if (
            not isinstance(summary, str)
            or not summary.strip()
        ):
            raise ValueError(
                "Invalid explanation summary."
            )

        for field in ("insights", "limitations"):

            values = payload[field]

            if not isinstance(values, list):
                raise ValueError(
                    "Expected an array."
                )

            if len(values) > 5:
                raise ValueError(
                    "Too many explanation items."
                )

            if any(
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 500
                for value in values
            ):
                raise ValueError(
                    "Invalid explanation item."
                )

        return BusinessExplanation(
            summary=summary.strip(),
            insights=tuple(
                value.strip()
                for value in payload["insights"]
            ),
            limitations=tuple(
                value.strip()
                for value in payload["limitations"]
            ),
        )

    @staticmethod
    def _fallback(
        result: SQLExecutionResult,
        partial_results: bool,
        latency_ms: float = 0.0,
    ) -> ExplanationResult:

        limitations = [
            "AI interpretation is unavailable. "
            "Use the returned database results."
        ]

        if partial_results:
            limitations.append(
                "Only partial query results are "
                "available for interpretation."
            )

        return ExplanationResult(
            status="fallback",
            explanation=BusinessExplanation(
                summary=(
                    "The analytical query returned "
                    f"{result.row_count} row(s). "
                    "The database results remain available."
                ),
                limitations=tuple(limitations),
            ),
            latency_ms=round(latency_ms, 3),
            partial_results=partial_results,
        )

    def explain(
        self,
        question: str,
        sql: str,
        result: SQLExecutionResult,
    ) -> ExplanationResult:

        validated_question = (
            self._question_validator.validate(
                question
            )
        )

        if not isinstance(
            result,
            SQLExecutionResult,
        ):
            raise TypeError(
                "Expected SQLExecutionResult."
            )

        if (
            result.row_count != len(result.rows)
            or any(
                len(row) != len(result.columns)
                for row in result.rows
            )
        ):
            raise ValueError(
                "Inconsistent query results."
            )

        if (
            not isinstance(sql, str)
            or not sql.strip()
            or len(sql) > 10000
        ):
            raise ValueError(
                "Invalid executed SQL."
            )

        if result.row_count == 0:

            return ExplanationResult(
                status="empty_results",
                explanation=BusinessExplanation(
                    summary=(
                        "The query returned no matching "
                        "records."
                    ),
                    limitations=(
                        "No matching rows are available "
                        "for interpretation.",
                    ),
                ),
                partial_results=result.truncated,
            )

        partial_results = (
            result.truncated
            or result.row_count
            > self.MAX_CONTEXT_ROWS
        )

        started = perf_counter()

        try:

            context, partial_results = (
                self._build_context(
                    validated_question.question,
                    sql,
                    result,
                )
            )

            if not json.loads(context)["rows"]:

                return self._fallback(
                    result,
                    partial_results=True,
                )

            response = self._provider.generate(
                prompt=context,
                system_prompt=(
                    EXPLANATION_SYSTEM_PROMPT
                ),
            )

            explanation = self._parse_response(
                response.content
            )

            if partial_results:

                limitations = (
                    explanation.limitations[:4]
                    + (
                        "The explanation covers only "
                        "the supplied query results.",
                    )
                )

                explanation = (
                    explanation.model_copy(
                        update={
                            "limitations": limitations,
                        }
                    )
                )

            elapsed_ms = (
                perf_counter() - started
            ) * 1000

            return ExplanationResult(
                status="success",
                explanation=explanation,
                provider=response.provider,
                model=response.model,
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                total_tokens=response.total_tokens,
                latency_ms=round(elapsed_ms, 3),
                partial_results=partial_results,
            )

        except (
            LLMError,
            ValueError,
            TypeError,
            ValidationError,
            RecursionError,
        ):

            elapsed_ms = (
                perf_counter() - started
            ) * 1000

            return self._fallback(
                result,
                partial_results,
                elapsed_ms,
            )
