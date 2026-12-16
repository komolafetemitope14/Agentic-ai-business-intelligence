
from enum import Enum
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.sql_generation import MAX_SQL_CHARACTERS


MAX_VIOLATION_MESSAGE_CHARACTERS = 500


class SQLValidationErrorCode(str, Enum):
    """Standard SQL validation failure categories."""

    INVALID_SQL = "invalid_sql"

    PARSE_ERROR = "parse_error"

    MULTIPLE_STATEMENTS = "multiple_statements"

    PROHIBITED_OPERATION = "prohibited_operation"

    UNAUTHORIZED_TABLE = "unauthorized_table"

    UNAUTHORIZED_COLUMN = "unauthorized_column"

    PROHIBITED_FUNCTION = "prohibited_function"

    EXTERNAL_RESOURCE_ACCESS = "external_resource_access"

    UNSUPPORTED_EXPRESSION = "unsupported_expression"

    QUERY_COMPLEXITY_EXCEEDED = "query_complexity_exceeded"

    INVALID_SCHEMA = "invalid_schema"

    VALIDATION_FAILED = "validation_failed"


class SQLValidationViolation(BaseModel):
    """A structured SQL validation failure."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    code: SQLValidationErrorCode

    message: str = Field(
        min_length=1,
        max_length=MAX_VIOLATION_MESSAGE_CHARACTERS,
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "Violation message cannot be blank."
            )

        return value


class SQLValidationRequest(BaseModel):
    """An untrusted SQL candidate and its authorized schema."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    sql: str = Field(
        min_length=1,
        max_length=MAX_SQL_CHARACTERS,
    )

    database_schema: DatabaseSchema

    @field_validator("sql")
    @classmethod
    def validate_sql(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "SQL candidate cannot be blank."
            )

        return value

    @field_validator("database_schema")
    @classmethod
    def validate_database_schema(
        cls,
        value: DatabaseSchema,
    ) -> DatabaseSchema:

        if not value.tables:
            raise ValueError(
                "Database schema must contain at least one table."
            )

        return value


class SQLValidationResult(BaseModel):
    """The structured outcome of SQL validation."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    status: Literal["valid", "invalid"]

    normalized_sql: str | None = Field(
        min_length=1,
        max_length=MAX_SQL_CHARACTERS,
    )

    violations: tuple[SQLValidationViolation, ...] = ()

    @field_validator("normalized_sql")
    @classmethod
    def validate_normalized_sql(
        cls,
        value: str | None,
    ) -> str | None:

        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError(
                "Normalized SQL cannot be blank."
            )

        return value

    @model_validator(mode="after")
    def validate_result_contract(self) -> Self:

        if self.status == "valid":

            if self.normalized_sql is None:
                raise ValueError(
                    "Valid results require normalized SQL."
                )

            if self.violations:
                raise ValueError(
                    "Valid results cannot contain violations."
                )

        else:

            if self.normalized_sql is not None:
                raise ValueError(
                    "Invalid results cannot contain normalized SQL."
                )

            if not self.violations:
                raise ValueError(
                    "Invalid results require at least one violation."
                )

        return self

    @property
    def is_valid(self) -> bool:
        return self.status == "valid"

    @property
    def is_invalid(self) -> bool:
        return self.status == "invalid"

    @property
    def violation_count(self) -> int:
        return len(self.violations)

