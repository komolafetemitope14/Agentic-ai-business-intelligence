from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationRequest,
    SQLValidationResult,
    SQLValidationViolation,
)
from backend.app.services.sql_parser import (
    SQLParserService,
    SQLParsingError,
)
from backend.app.services.sql_operation_validator import (
    SQLOperationValidator,
    SQLOperationValidationError,
)
from backend.app.services.sql_table_validator import (
    SQLTableValidationError,
)
from backend.app.services.sql_column_validator import (
    SQLColumnValidationError,
)
from backend.app.services.sql_multi_scope_validator import (
    SQLMultiScopeValidator,
)
from backend.app.services.sql_safety_policy import (
    SQLSafetyPolicy,
)


class SQLValidationService:
    """Coordinate deterministic SQL authorization."""

    HANDLED_ERRORS = (
        SQLParsingError,
        SQLOperationValidationError,
        SQLTableValidationError,
        SQLColumnValidationError,
    )

    def __init__(self) -> None:
        self._parser = SQLParserService()
        self._operation_validator = SQLOperationValidator()
        self._safety_policy = SQLSafetyPolicy()
        self._column_validator = SQLMultiScopeValidator()

    @staticmethod
    def _invalid(
        code: SQLValidationErrorCode,
        message: str,
    ) -> SQLValidationResult:
        return SQLValidationResult(
            status="invalid",
            normalized_sql=None,
            violations=(
                SQLValidationViolation(
                    code=code,
                    message=message,
                ),
            ),
        )

    def validate(
        self,
        sql: str,
        schema: DatabaseSchema,
    ) -> SQLValidationResult:
        try:
            statement = self._parser.parse(sql)

            if (
                not isinstance(schema, DatabaseSchema)
                or not schema.tables
            ):
                return self._invalid(
                    SQLValidationErrorCode.INVALID_SCHEMA,
                    "A nonempty database schema is required.",
                )

            request = SQLValidationRequest(
                sql=sql,
                database_schema=schema,
            )

            self._operation_validator.validate(statement)

            self._safety_policy.validate(statement)

            self._column_validator.validate(
                statement,
                request.database_schema,
            )

            return SQLValidationResult(
                status="valid",
                normalized_sql=request.sql,
                violations=(),
            )

        except self.HANDLED_ERRORS as error:
            return self._invalid(
                error.code,
                error.message,
            )

        except RecursionError:
            return self._invalid(
                SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                "SQL validation exceeds complexity limits.",
            )

        except Exception:
            return self._invalid(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "SQL validation could not be completed.",
            )
