from sqlglot import exp
from sqlglot.errors import OptimizeError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationViolation,
)
from backend.app.services.sql_operation_validator import (
    SQLOperationValidator,
)
from backend.app.services.sql_table_validator import (
    SQLTableValidator,
)


class SQLColumnValidationError(Exception):
    """Raised when SQL column authorization fails."""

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


class SQLColumnValidator:
    """Authorize original and qualified SQL column references."""

    DIALECT = "duckdb"

    ASCII_CASE_MAP = str.maketrans(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "abcdefghijklmnopqrstuvwxyz",
    )

    def __init__(self) -> None:
        self._operation_validator = SQLOperationValidator()
        self._table_validator = SQLTableValidator()

    @classmethod
    def _normalize_identifier(cls, value: str) -> str:
        return value.translate(cls.ASCII_CASE_MAP)

    def _build_schema_mapping(
        self,
        schema: DatabaseSchema,
    ) -> dict[str, dict[str, str]]:
        return {
            self._normalize_identifier(table.table_name): {
                self._normalize_identifier(column.column_name):
                    column.data_type
                for column in table.columns
            }
            for table in schema.tables
        }

    def _validate_supported_structure(
        self,
        statement: exp.Expression,
    ) -> None:
        selects = list(statement.find_all(exp.Select))

        if len(selects) != 1:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Nested column scopes are not supported yet.",
            )

        for node in statement.walk():

            if (
                type(node).__name__ == "Columns"
                or (
                    isinstance(node, exp.Anonymous)
                    and node.name.upper() == "COLUMNS"
                )
            ):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Dynamic column selection is prohibited.",
                )

            if isinstance(node, exp.Star):
                if (
                    not isinstance(node.parent, exp.Count)
                    or node.parent.this is not node
                    or any(node.args.values())
                ):
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Only COUNT(*) wildcard usage is supported.",
                    )

            if isinstance(node, exp.Join):
                method = str(
                    node.args.get("method") or ""
                ).upper()

                if node.args.get("using") or method == "NATURAL":
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Implicit join column resolution is unsupported.",
                    )

            if isinstance(node, exp.TableAlias):
                if node.args.get("columns"):
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Source column renaming is unsupported.",
                    )

            if isinstance(node, exp.Column):
                if (
                    node.args.get("db")
                    or node.args.get("catalog")
                    or not isinstance(node.this, exp.Identifier)
                ):
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Unsupported column reference structure.",
                    )

    def _get_source_columns(
        self,
        statement: exp.Expression,
        schema_mapping: dict[str, dict[str, str]],
    ) -> dict[str, set[str]]:
        scopes = traverse_scope(statement)

        if (
            len(scopes) != 1
            or not isinstance(statement, exp.Select)
            or scopes[0].expression is not statement
        ):
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Unable to establish a supported column scope.",
            )

        source_columns: dict[str, set[str]] = {}

        for alias, (_, source) in (
            scopes[0].selected_sources.items()
        ):

            if not isinstance(source, exp.Table):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported column source.",
                )

            table_name = self._normalize_identifier(
                source.name
            )

            source_alias = self._normalize_identifier(
                alias
            )

            if table_name not in schema_mapping:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNAUTHORIZED_TABLE,
                    "Column source is not authorized.",
                )

            if source_alias in source_columns:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Duplicate source aliases are prohibited.",
                )

            source_columns[source_alias] = set(
                schema_mapping[table_name]
            )

        return source_columns

    def _get_original_output_names(
        self,
        statement: exp.Select,
    ) -> set[str]:
        names: list[str] = []

        for projection in statement.expressions:

            if isinstance(projection, exp.Alias):
                name = projection.alias

            elif isinstance(projection, exp.Column):
                name = projection.name

            else:
                continue

            if name:
                names.append(
                    self._normalize_identifier(name)
                )

        if len(names) != len(set(names)):
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Duplicate output names are prohibited.",
            )

        return set(names)

    def _is_order_by_alias(
        self,
        column: exp.Column,
        statement: exp.Select,
        output_names: set[str],
    ) -> bool:
        ordered = column.parent

        if not isinstance(ordered, exp.Ordered):
            return False

        if ordered.this is not column:
            return False

        order = ordered.parent

        if not isinstance(order, exp.Order):
            return False

        if statement.args.get("order") is not order:
            return False

        return (
            self._normalize_identifier(column.name)
            in output_names
        )

    def _is_supported_original_alias(
        self,
        column: exp.Column,
        statement: exp.Select,
        output_names: set[str],
    ) -> bool:
        name = self._normalize_identifier(column.name)

        if name not in output_names:
            return False

        if self._is_order_by_alias(
            column,
            statement,
            output_names,
        ):
            return True

        current = column.parent

        while current is not None and current is not statement:

            if isinstance(
                current,
                (exp.Window, exp.Join, exp.Filter),
            ):
                return False

            if current.parent is statement:
                return any(
                    statement.args.get(key) is current
                    for key in (
                        "group",
                        "having",
                        "qualify",
                    )
                )

            current = current.parent

        return False

    def _audit_original_columns(
        self,
        statement: exp.Select,
        schema_mapping: dict[str, dict[str, str]],
    ) -> None:
        source_columns = self._get_source_columns(
            statement,
            schema_mapping,
        )

        output_names = self._get_original_output_names(
            statement
        )

        for column in statement.find_all(exp.Column):

            name = self._normalize_identifier(column.name)

            if column.table:

                alias = self._normalize_identifier(
                    column.table
                )

                if (
                    alias not in source_columns
                    or name not in source_columns[alias]
                ):
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                        "SQL references an unauthorized column.",
                    )

                continue

            matches = [
                alias
                for alias, columns in source_columns.items()
                if name in columns
            ]

            if len(matches) == 1:
                continue

            if len(matches) > 1:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                    "SQL contains an ambiguous column.",
                )

            if self._is_supported_original_alias(
                column,
                statement,
                output_names,
            ):
                continue

            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                "Original SQL contains an unauthorized column.",
            )

    def _qualify_statement(
        self,
        statement: exp.Expression,
        schema_mapping: dict[str, dict[str, str]],
    ) -> exp.Expression:
        try:
            return qualify(
                statement.copy(),
                dialect=self.DIALECT,
                schema=schema_mapping,
                expand_stars=False,
                validate_qualify_columns=True,
                allow_partial_qualification=False,
                quote_identifiers=False,
                identify=False,
            )

        except OptimizeError:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                "SQL contains an unknown or ambiguous column.",
            ) from None

    def _audit_columns(
        self,
        statement: exp.Expression,
        schema_mapping: dict[str, dict[str, str]],
    ) -> None:
        source_columns = self._get_source_columns(
            statement,
            schema_mapping,
        )

        names = [
            self._normalize_identifier(name)
            for name in statement.named_selects
        ]

        if len(names) != len(set(names)):
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Duplicate output names are prohibited.",
            )

        output_names = set(names)

        for column in statement.find_all(exp.Column):

            if (
                not isinstance(column.this, exp.Identifier)
                or column.args.get("db")
                or column.args.get("catalog")
            ):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported column reference structure.",
                )

            column_name = self._normalize_identifier(
                column.name
            )

            if not column.table:

                if self._is_order_by_alias(
                    column,
                    statement,
                    output_names,
                ):
                    continue

                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                    "SQL contains an unresolved column reference.",
                )

            table_alias = self._normalize_identifier(
                column.table
            )

            if (
                table_alias not in source_columns
                or column_name not in source_columns[table_alias]
            ):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                    "SQL references an unauthorized column.",
                )

    def validate(
        self,
        statement: exp.Expression,
        schema: DatabaseSchema,
    ) -> None:
        """Validate columns without executing or modifying SQL."""

        self._operation_validator.validate(statement)

        self._table_validator.validate(statement, schema)

        try:
            self._validate_supported_structure(statement)

            schema_mapping = self._build_schema_mapping(schema)

            self._audit_original_columns(
                statement,
                schema_mapping,
            )

            qualified = self._qualify_statement(
                statement,
                schema_mapping,
            )

            self._validate_supported_structure(qualified)

            self._audit_columns(
                qualified,
                schema_mapping,
            )

        except SQLColumnValidationError:
            raise

        except RecursionError:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                "Column resolution exceeds complexity limits.",
            ) from None

        except Exception:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "Unable to complete SQL column validation.",
            ) from None
