from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class SQLExecutionErrorCode(str, Enum):
    VALIDATION_REJECTED = "validation_rejected"
    DATABASE_INITIALIZATION_FAILED = (
        "database_initialization_failed"
    )
    QUERY_TIMEOUT = "query_timeout"
    QUERY_EXECUTION_FAILED = "query_execution_failed"
    RESULT_SERIALIZATION_FAILED = (
        "result_serialization_failed"
    )
    RESULT_SIZE_EXCEEDED = "result_size_exceeded"


class SQLExecutionResult(BaseModel):
    """Represent bounded analytical query results."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
    )

    columns: tuple[str, ...]

    rows: tuple[tuple[JsonValue, ...], ...]

    row_count: int = Field(ge=0, le=1000)

    truncated: bool

    execution_time_ms: float = Field(ge=0)
