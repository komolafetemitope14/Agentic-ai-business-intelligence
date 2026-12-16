
from sqlglot import exp

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationViolation,
)


class SQLOperationValidationError(Exception):
    """A controlled SQL operation policy violation."""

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


class SQLOperationValidator:
    """Enforce a restrictive read-only operation policy."""

    PROHIBITED_NODE_TYPES = frozenset({
        "Alter",
        "Analyze",
        "Attach",
        "Cache",
        "Call",
        "Command",
        "Commit",
        "Copy",
        "Create",
        "Delete",
        "Detach",
        "Drop",
        "Execute",
        "Export",
        "Grant",
        "Insert",
        "Install",
        "Into",
        "Load",
        "LoadData",
        "Lock",
        "Merge",
        "Pragma",
        "Refresh",
        "RenameTable",
        "Revoke",
        "Rollback",
        "Set",
        "SetItem",
        "Transaction",
        "TruncateTable",
        "Uncache",
        "Update",
        "Use",
    })

    UNSUPPORTED_NODE_TYPES = frozenset({
        "Union",
        "Intersect",
        "Except",
    })

    def validate(
        self,
        statement: exp.Expression,
    ) -> None:
        """Validate operation types without executing SQL."""

        if not isinstance(statement, exp.Expression):
            raise SQLOperationValidationError(
                SQLValidationErrorCode.INVALID_SQL,
                "A parsed SQL expression is required.",
            )

        if type(statement).__name__ in (
            self.UNSUPPORTED_NODE_TYPES
        ):
            raise SQLOperationValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "SQL set operations are not supported.",
            )

        if not isinstance(statement, exp.Select):
            raise SQLOperationValidationError(
                SQLValidationErrorCode.PROHIBITED_OPERATION,
                "Only SELECT statements are permitted.",
            )

        self._validate_operations(statement)

        self._validate_query_structure(statement)

    def _validate_operations(
        self,
        statement: exp.Expression,
    ) -> None:
        """Inspect operation types throughout the AST."""

        for node in statement.walk():

            node_type = type(node).__name__

            if node_type in self.PROHIBITED_NODE_TYPES:
                raise SQLOperationValidationError(
                    SQLValidationErrorCode.PROHIBITED_OPERATION,
                    "SQL candidate contains a prohibited operation.",
                )

            if node_type in self.UNSUPPORTED_NODE_TYPES:
                raise SQLOperationValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "SQL set operations are not supported.",
                )

            if (
                isinstance(node, exp.With)
                and node.args.get("recursive")
            ):
                raise SQLOperationValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Recursive common table expressions are not supported.",
                )

    def _validate_query_structure(
        self,
        statement: exp.Expression,
    ) -> None:
        """Validate CTE and subquery body structures."""

        for node in statement.walk():

            if isinstance(node, exp.CTE):

                if not isinstance(node.this, exp.Select):
                    raise SQLOperationValidationError(
                        SQLValidationErrorCode.PROHIBITED_OPERATION,
                        "Common table expressions must contain SELECT queries.",
                    )

            if isinstance(node, exp.Subquery):

                if not isinstance(node.this, exp.Select):
                    raise SQLOperationValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Only SELECT subqueries are supported.",
                    )

