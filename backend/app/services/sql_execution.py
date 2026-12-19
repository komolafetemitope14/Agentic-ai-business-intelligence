import json
import math

from datetime import date, datetime, time
from decimal import Decimal
from threading import Event, Timer
from time import perf_counter

import duckdb
import pandas as pd

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)
from backend.app.schemas.sql_execution import (
    SQLExecutionErrorCode,
    SQLExecutionResult,
)
from backend.app.services.secure_database import (
    SecureDatabaseError,
    SecureDatabaseService,
)
from backend.app.services.sql_validation import (
    SQLValidationService,
)


class SQLExecutionError(Exception):
    """Represent sanitized query execution failures."""

    def __init__(
        self,
        code: SQLExecutionErrorCode,
        message: str,
    ) -> None:
        self.code = code
        self.message = message

        super().__init__(message)

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code.value,
            "message": self.message,
        }


class SQLExecutionService:
    """Validate and execute bounded analytical queries."""

    MAX_ROWS = 1000
    MAX_RESULT_BYTES = 2 * 1024 * 1024
    DEFAULT_TIMEOUT_SECONDS = 10.0

    def __init__(
        self,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:

        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(
                timeout_seconds,
                (int, float),
            )
            or not math.isfinite(timeout_seconds)
            or not 0 < timeout_seconds <= 30
        ):
            raise ValueError(
                "Timeout must be between 0 and 30 seconds."
            )

        self._timeout_seconds = timeout_seconds
        self._validator = SQLValidationService()

    @staticmethod
    def _discover_schema(
        database: SecureDatabaseService,
    ) -> DatabaseSchema:

        columns = database.get_table_schema("sales")

        return DatabaseSchema(
            tables=(
                TableSchema(
                    table_name="sales",
                    columns=tuple(
                        ColumnSchema.model_validate(column)
                        for column in columns
                    ),
                ),
            ),
        )

    @staticmethod
    def _serialize_value(value):

        if value is None:
            return None

        if isinstance(value, (str, bool, int)):
            return value

        if isinstance(value, float):
            if math.isfinite(value):
                return value

            return None

        if isinstance(value, Decimal):
            if not value.is_finite():
                return None

            return str(value)

        if isinstance(value, (datetime, date, time)):
            return value.isoformat()

        raise SQLExecutionError(
            SQLExecutionErrorCode.RESULT_SERIALIZATION_FAILED,
            "The query returned an unsupported value type.",
        )

    def _serialize_results(
        self,
        columns,
        raw_rows,
        elapsed_ms,
    ) -> SQLExecutionResult:

        truncated = len(raw_rows) > self.MAX_ROWS

        rows = tuple(
            tuple(
                self._serialize_value(value)
                for value in row
            )
            for row in raw_rows[:self.MAX_ROWS]
        )

        result = SQLExecutionResult(
            columns=tuple(columns),
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            execution_time_ms=round(elapsed_ms, 3),
        )

        encoded = json.dumps(
            result.model_dump(mode="json"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(encoded) > self.MAX_RESULT_BYTES:
            raise SQLExecutionError(
                SQLExecutionErrorCode.RESULT_SIZE_EXCEEDED,
                "Query results exceed the response size limit.",
            )

        return result

    def _execute_query(
        self,
        database: SecureDatabaseService,
        sql: str,
    ) -> SQLExecutionResult:

        connection = database._connection

        timed_out = Event()

        def interrupt_query():
            timed_out.set()
            connection.interrupt()

        timer = Timer(
            self._timeout_seconds,
            interrupt_query,
        )

        timer.daemon = True

        started = perf_counter()

        timer.start()

        try:
            # Independently check DuckDB's statement type.
            statements = connection.extract_statements(sql)

            if (
                len(statements) != 1
                or statements[0].type
                != duckdb.StatementType.SELECT
            ):
                raise SQLExecutionError(
                    SQLExecutionErrorCode.VALIDATION_REJECTED,
                    "Only a single SELECT statement is permitted.",
                )

            if timed_out.is_set():
                raise SQLExecutionError(
                    SQLExecutionErrorCode.QUERY_TIMEOUT,
                    "The query exceeded its execution deadline.",
                )

            cursor = connection.execute(sql)

            columns = [
                column[0]
                for column in cursor.description
            ]

            raw_rows = cursor.fetchmany(
                self.MAX_ROWS + 1
            )

        except duckdb.Error:
            if timed_out.is_set():
                raise SQLExecutionError(
                    SQLExecutionErrorCode.QUERY_TIMEOUT,
                    "The query exceeded its execution deadline.",
                ) from None

            raise SQLExecutionError(
                SQLExecutionErrorCode.QUERY_EXECUTION_FAILED,
                "Unable to execute the analytical query.",
            ) from None

        finally:
            timer.cancel()
            timer.join()

        elapsed_ms = (
            perf_counter() - started
        ) * 1000

        if (
            timed_out.is_set()
            or elapsed_ms > self._timeout_seconds * 1000
        ):
            raise SQLExecutionError(
                SQLExecutionErrorCode.QUERY_TIMEOUT,
                "The query exceeded its execution deadline.",
            )

        return self._serialize_results(
            columns,
            raw_rows,
            elapsed_ms,
        )

    def execute(
        self,
        sql: str,
        dataframe: pd.DataFrame,
    ) -> SQLExecutionResult:

        try:
            with SecureDatabaseService(
                dataframe
            ) as database:

                schema = self._discover_schema(
                    database
                )

                validation = self._validator.validate(
                    sql,
                    schema,
                )

                if (
                    not validation.is_valid
                    or validation.normalized_sql is None
                ):
                    raise SQLExecutionError(
                        SQLExecutionErrorCode.VALIDATION_REJECTED,
                        "The SQL candidate failed validation.",
                    )

                return self._execute_query(
                    database,
                    validation.normalized_sql,
                )

        except SQLExecutionError:
            raise

        except SecureDatabaseError:
            raise SQLExecutionError(
                SQLExecutionErrorCode.DATABASE_INITIALIZATION_FAILED,
                "Unable to prepare the analytical database.",
            ) from None

        except Exception:
            raise SQLExecutionError(
                SQLExecutionErrorCode.QUERY_EXECUTION_FAILED,
                "Unable to complete query execution.",
            ) from None
