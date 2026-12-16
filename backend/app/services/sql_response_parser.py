"""Parse untrusted LLM responses into structured SQL candidates."""

import json

from pydantic import ValidationError

from backend.app.schemas.sql_generation import (
    SQLGenerationResponse,
)


MAX_RAW_RESPONSE_CHARACTERS = 80_000


class SQLResponseParseError(Exception):
    """Raised when an LLM response cannot be safely parsed."""


class SQLResponseParser:
    """Parse and validate structured Text-to-SQL responses."""

    @staticmethod
    def _reject_duplicate_keys(
        pairs: list[tuple[str, object]],
    ) -> dict[str, object]:
        """Reject JSON objects containing duplicate keys."""

        result = {}

        for key, value in pairs:
            if key in result:
                raise SQLResponseParseError(
                    "JSON response contains duplicate keys."
                )

            result[key] = value

        return result

    @staticmethod
    def _reject_invalid_constant(value: str) -> None:
        """Reject non-standard JSON numeric constants."""

        raise SQLResponseParseError(
            "JSON response contains an invalid constant."
        )

    def parse(
        self,
        content: str,
    ) -> SQLGenerationResponse:
        """Convert raw LLM text into a validated response."""

        if not isinstance(content, str):
            raise SQLResponseParseError(
                "LLM response must be a string."
            )

        if len(content) > MAX_RAW_RESPONSE_CHARACTERS:
            raise SQLResponseParseError(
                "LLM response exceeds the maximum size."
            )

        normalized = content.strip()

        if not normalized:
            raise SQLResponseParseError(
                "LLM response cannot be empty."
            )

        try:
            payload = json.loads(
                normalized,
                object_pairs_hook=self._reject_duplicate_keys,
                parse_constant=self._reject_invalid_constant,
            )

        except (ValueError, RecursionError):
            raise SQLResponseParseError(
                "LLM response contains invalid JSON."
            ) from None

        if not isinstance(payload, dict):
            raise SQLResponseParseError(
                "LLM response must contain a JSON object."
            )

        try:
            return SQLGenerationResponse.model_validate(
                payload
            )

        except ValidationError:
            raise SQLResponseParseError(
                "LLM response violates the SQL generation contract."
            ) from None
