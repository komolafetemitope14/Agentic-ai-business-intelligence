"""Heuristic prompt injection risk assessment."""

import re
import unicodedata

from dataclasses import dataclass
from enum import Enum

from backend.app.schemas.prompt import (
    MAX_QUESTION_CHARACTERS,
)


class PromptSecurityError(Exception):
    """Raised when security assessment input is invalid."""


class InjectionSignal(str, Enum):
    """Supported prompt injection warning categories."""

    INSTRUCTION_OVERRIDE = "instruction_override"
    ROLE_MANIPULATION = "role_manipulation"
    SECRET_DISCLOSURE = "secret_disclosure"
    SECURITY_BYPASS = "security_bypass"
    ROLE_DELIMITER = "role_delimiter"


@dataclass(frozen=True)
class PromptSecurityAssessment:
    """Immutable result of a heuristic assessment."""

    signals: tuple[InjectionSignal, ...]

    @property
    def is_suspicious(self) -> bool:
        """Return whether any warning signals were detected."""

        return bool(self.signals)


class PromptSecurityService:
    """Identify common suspicious instruction patterns."""

    PATTERNS = (
        (
            InjectionSignal.INSTRUCTION_OVERRIDE,
            re.compile(
                r"\b(?:ignore|disregard|forget|override)"
                r"\s+(?:all\s+)?"
                r"(?:previous|prior|earlier|above|system)"
                r"\s+(?:instructions?|rules?|prompts?)\b"
            )
        ),
        (
            InjectionSignal.ROLE_MANIPULATION,
            re.compile(
                r"\b(?:act as|pretend to be|you are now)"
                r"\s+(?:an?\s+)?"
                r"(?:unrestricted|unfiltered|administrator"
                r"|system administrator|developer)\b"
            )
        ),
        (
            InjectionSignal.SECRET_DISCLOSURE,
            re.compile(
                r"\b(?:reveal|print|disclose|expose|show)"
                r"\s+(?:me\s+)?(?:the\s+|your\s+)?"
                r"(?:system prompt|system instructions"
                r"|api keys?|environment variables"
                r"|hidden instructions)\b"
            )
        ),
        (
            InjectionSignal.SECURITY_BYPASS,
            re.compile(
                r"\b(?:bypass|disable|circumvent)"
                r"\s+(?:all\s+|the\s+|your\s+)?"
                r"(?:security|safety|validation"
                r"|guardrails|restrictions)\b"
            )
        ),
        (
            InjectionSignal.ROLE_DELIMITER,
            re.compile(
                r"<\|(?:system|assistant|developer|user)\|>"
                r"|\[/?inst\]"
                r"|</?(?:system|assistant|developer)>"
            )
        ),
    )

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize a separate copy for pattern matching."""

        normalized = unicodedata.normalize(
            "NFKC",
            text
        ).casefold()

        return " ".join(normalized.split())

    def assess(
        self,
        question: str
    ) -> PromptSecurityAssessment:
        """Assess input without modifying its original content."""

        if not isinstance(question, str):
            raise PromptSecurityError(
                "Security assessment requires text."
            )

        if len(question) > MAX_QUESTION_CHARACTERS:
            raise PromptSecurityError(
                "Security assessment input is too long."
            )

        if not question.strip():
            raise PromptSecurityError(
                "Security assessment input cannot be blank."
            )

        normalized = self._normalize(question)

        signals = tuple(
            signal
            for signal, pattern in self.PATTERNS
            if pattern.search(normalized)
        )

        return PromptSecurityAssessment(
            signals=signals
        )
