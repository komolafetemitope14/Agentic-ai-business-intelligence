from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
)
from backend.app.services.schema_security import (
    SchemaSecurityError,
    SchemaSecurityService,
)


class SQLTableValidationError(Exception):
    """Represent a controlled table authorization failure."""

    def __init__(
        self,
        code: SQLValidationErrorCode,
        message: str,
    ) -> None:

        super().__init__(message)

        self.code = code
        self.message = message

    def to_dict(self) -> dict[str, str]:

        return {
            "code": self.code.value,
            "message": self.message,
        }


class SQLTableValidator:
    """Authorize physical SQL table references."""

    ASCII_CASE_MAP = str.maketrans(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "abcdefghijklmnopqrstuvwxyz",
    )

    def __init__(self) -> None:

        self._schema_security = SchemaSecurityService()

    @classmethod
    def _normalize_identifier(
        cls,
        value: str,
    ) -> str:
        """Apply DuckDB-compatible ASCII case normalization."""

        return value.translate(
            cls.ASCII_CASE_MAP
        )

    def _normalize_statement(
        self,
        statement: exp.Expression,
    ) -> exp.Expression:
        """Normalize identifiers on an independent AST copy."""

        normalized = statement.copy()

        for identifier in normalized.find_all(
            exp.Identifier
        ):

            identifier.set(
                "this",
                self._normalize_identifier(
                    identifier.this
                ),
            )

        return normalized

    def _get_authorized_tables(
        self,
        schema: DatabaseSchema,
    ) -> set[str]:

        if not isinstance(schema, DatabaseSchema):

            raise SQLTableValidationError(
                SQLValidationErrorCode.INVALID_SCHEMA,
                "A validated database schema is required.",
            )

        if not schema.tables:

            raise SQLTableValidationError(
                SQLValidationErrorCode.INVALID_SCHEMA,
                "Database schema contains no tables.",
            )

        try:

            self._schema_security.validate_schema(
                schema
            )

        except SchemaSecurityError:

            raise SQLTableValidationError(
                SQLValidationErrorCode.INVALID_SCHEMA,
                "Database schema violates security requirements.",
            ) from None

        return {
            self._normalize_identifier(
                table.table_name
            )
            for table in schema.tables
        }

    def _validate_physical_table(
        self,
        table: exp.Table,
        authorized_tables: set[str],
    ) -> None:

        if not isinstance(
            table.this,
            exp.Identifier,
        ):

            raise SQLTableValidationError(
                SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS,
                "Non-identifier table sources are prohibited.",
            )

        if (
            table.args.get("db")
            or table.args.get("catalog")
        ):

            raise SQLTableValidationError(
                SQLValidationErrorCode.UNAUTHORIZED_TABLE,
                "Qualified database or schema references are prohibited.",
            )

        table_name = self._normalize_identifier(
            table.name
        )

        if table_name not in authorized_tables:

            raise SQLTableValidationError(
                SQLValidationErrorCode.UNAUTHORIZED_TABLE,
                "SQL references an unauthorized table.",
            )

    def validate(
        self,
        statement: exp.Expression,
        schema: DatabaseSchema,
    ) -> None:
        """Validate physical sources without executing SQL."""

        if not isinstance(
            statement,
            exp.Select,
        ):

            raise SQLTableValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "A SELECT expression is required.",
            )

        authorized_tables = self._get_authorized_tables(
            schema
        )

        try:

            normalized_statement = (
                self._normalize_statement(statement)
            )

            scopes = traverse_scope(
                normalized_statement
            )

            if not scopes:

                raise SQLTableValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unable to identify SQL query scopes.",
                )

            inspected_tables: set[int] = set()

            for scope in scopes:

                for node, source in (
                    scope.selected_sources.values()
                ):

                    if isinstance(node, exp.Table):

                        inspected_tables.add(
                            id(node)
                        )

                        if not isinstance(
                            node.this,
                            exp.Identifier,
                        ):

                            raise SQLTableValidationError(
                                SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS,
                                "Non-identifier table sources are prohibited.",
                            )

                        if (
                            node.args.get("db")
                            or node.args.get("catalog")
                        ):

                            raise SQLTableValidationError(
                                SQLValidationErrorCode.UNAUTHORIZED_TABLE,
                                "Qualified database or schema references are prohibited.",
                            )

                    if isinstance(source, exp.Table):

                        inspected_tables.add(
                            id(source)
                        )

                        self._validate_physical_table(
                            source,
                            authorized_tables,
                        )

                    elif isinstance(source, Scope):

                        if not isinstance(
                            source.expression,
                            exp.Select,
                        ):

                            raise SQLTableValidationError(
                                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                                "Unsupported derived query source.",
                            )

                    else:

                        raise SQLTableValidationError(
                            SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                            "Unsupported SQL table source.",
                        )

            for table in normalized_statement.find_all(
                exp.Table
            ):

                if id(table) not in inspected_tables:

                    raise SQLTableValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "SQL contains an unresolved table reference.",
                    )

        except SQLTableValidationError:

            raise

        except Exception:

            raise SQLTableValidationError(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "Unable to validate SQL table references.",
            ) from None
