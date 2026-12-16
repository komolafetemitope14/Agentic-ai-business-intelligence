
import unicodedata

import sqlglot

from sqlglot import exp
from sqlglot.errors import (
    ErrorLevel,
    ParseError,
    TokenError,
)

from backend.app.schemas.sql_generation import (
    MAX_SQL_CHARACTERS,
)

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationViolation,
)


class SQLParsingError(Exception):
    """A controlled SQL parsing failure."""

    def __init__(
        self,
        code: SQLValidationErrorCode,
        message: str,
    ) -> None:

        super().__init__(message)

        self.violation = SQLValidationViolation(
            code=code,
            message=message,
        )

    @property
    def code(self) -> SQLValidationErrorCode:
        return self.violation.code

    @property
    def message(self) -> str:
        return self.violation.message

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code.value,
            "message": self.message,
        }


class SQLParserService:
    """Parse untrusted SQL without executing it."""

    DIALECT = "duckdb"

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

    def _validate_input(self, sql: str) -> str:

        if not isinstance(sql, str):
            raise SQLParsingError(
                SQLValidationErrorCode.INVALID_SQL,
                "SQL candidate must be a string.",
            )

        if len(sql) > MAX_SQL_CHARACTERS:
            raise SQLParsingError(
                SQLValidationErrorCode.INVALID_SQL,
                "SQL candidate exceeds the maximum length.",
            )

        for character in sql:

            if character in self.ALLOWED_CONTROL_CHARACTERS:
                continue

            if (
                unicodedata.category(character)
                in self.PROHIBITED_CHARACTER_CATEGORIES
            ):
                raise SQLParsingError(
                    SQLValidationErrorCode.INVALID_SQL,
                    "SQL candidate contains unsupported characters.",
                )

        normalized_input = sql.strip()

        if not normalized_input:
            raise SQLParsingError(
                SQLValidationErrorCode.INVALID_SQL,
                "SQL candidate cannot be empty.",
            )

        return normalized_input

    def parse(self, sql: str) -> exp.Expression:
        """Return exactly one parsed SQL expression."""

        validated_sql = self._validate_input(sql)

        try:
            statements = sqlglot.parse(
                validated_sql,
                read=self.DIALECT,
                error_level=ErrorLevel.RAISE,
            )

        except (ParseError, TokenError):
            raise SQLParsingError(
                SQLValidationErrorCode.PARSE_ERROR,
                "Unable to parse the SQL candidate.",
            ) from None

        except RecursionError:
            raise SQLParsingError(
                SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                "SQL candidate exceeds parsing complexity limits.",
            ) from None

        except Exception:
            raise SQLParsingError(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "SQL parsing could not be completed.",
            ) from None

        if not statements:
            raise SQLParsingError(
                SQLValidationErrorCode.INVALID_SQL,
                "SQL candidate contains no statements.",
            )

        if len(statements) > 1:
            raise SQLParsingError(
                SQLValidationErrorCode.MULTIPLE_STATEMENTS,
                "Exactly one SQL statement is permitted.",
            )

        statement = statements[0]

        if statement is None:
            raise SQLParsingError(
                SQLValidationErrorCode.INVALID_SQL,
                "SQL candidate contains no executable statement.",
            )

        if not isinstance(statement, exp.Expression):
            raise SQLParsingError(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "SQL parser returned an invalid expression.",
            )

        return statement

