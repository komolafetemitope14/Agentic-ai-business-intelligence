"""Validate natural-language business questions."""

import unicodedata

from pydantic import ValidationError

from backend.app.schemas.prompt import BusinessQuestion


class QuestionValidationError(Exception):
    """Raised when a business question is invalid."""


class QuestionValidationService:
    """Validate business questions before prompt construction."""

    ALLOWED_CONTROL_CHARACTERS = frozenset({
        "\n",
        "\r",
        "\t",
    })

    PROHIBITED_CHARACTER_CATEGORIES = frozenset({
        "Cc",
        "Cf",
        "Cs",
    })

    def validate(
        self,
        question: str
    ) -> BusinessQuestion:
        """Return a validated and normalized business question."""

        if not isinstance(question, str):
            raise QuestionValidationError(
                "Business question must be a string."
            )

        self._validate_characters(question)

        try:
            return BusinessQuestion(
                question=question
            )

        except ValidationError:
            raise QuestionValidationError(
                "Business question violates input requirements."
            ) from None

    def _validate_characters(
        self,
        question: str
    ) -> None:
        """Reject unsupported control and formatting characters."""

        for character in question:

            if character in self.ALLOWED_CONTROL_CHARACTERS:
                continue

            category = unicodedata.category(character)

            if category in self.PROHIBITED_CHARACTER_CATEGORIES:
                raise QuestionValidationError(
                    "Business question contains unsupported characters."
                )
