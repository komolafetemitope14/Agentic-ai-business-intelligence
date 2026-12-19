from sqlglot import exp

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
    SQLValidationViolation,
)


class SQLOutputResolutionError(Exception):
    """Raised when intermediate output resolution fails."""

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


class SQLOutputResolver:
    """Resolve explicitly declared intermediate output names."""

    ASCII_CASE_MAP = str.maketrans(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "abcdefghijklmnopqrstuvwxyz",
    )

    @classmethod
    def _normalize_identifier(cls, value: str) -> str:
        return value.translate(cls.ASCII_CASE_MAP)

    def _validate_projection(
        self,
        projection: exp.Expression,
    ) -> None:
        for node in projection.walk():

            if (
                type(node).__name__ == "Columns"
                or (
                    isinstance(node, exp.Anonymous)
                    and node.name.upper() == "COLUMNS"
                )
            ):
                raise SQLOutputResolutionError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Dynamic intermediate columns are prohibited.",
                )

            if isinstance(node, exp.Star):

                if (
                    not isinstance(node.parent, exp.Count)
                    or node.parent.this is not node
                    or any(node.args.values())
                ):
                    raise SQLOutputResolutionError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Intermediate projection wildcards "
                        "are prohibited.",
                    )

            if isinstance(node, exp.Select):
                raise SQLOutputResolutionError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Nested projection queries are unsupported.",
                )

    def _resolve_projection_name(
        self,
        projection: exp.Expression,
    ) -> str:
        self._validate_projection(projection)

        if isinstance(projection, exp.Alias):

            identifier = projection.args.get("alias")

            if not isinstance(identifier, exp.Identifier):
                raise SQLOutputResolutionError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "An explicit output identifier is required.",
                )

            name = identifier.this

        elif isinstance(projection, exp.Column):

            if (
                not isinstance(projection.this, exp.Identifier)
                or projection.args.get("db")
                or projection.args.get("catalog")
            ):
                raise SQLOutputResolutionError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported intermediate column reference.",
                )

            name = projection.name

        else:
            raise SQLOutputResolutionError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Computed intermediate outputs require "
                "explicit aliases.",
            )

        if not isinstance(name, str) or not name.strip():
            raise SQLOutputResolutionError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Intermediate output names cannot be empty.",
            )

        return self._normalize_identifier(name)

    def resolve(
        self,
        statement: exp.Expression,
    ) -> tuple[str, ...]:
        """
        Resolve output names from original SELECT projections.

        This method does not authorize the underlying columns.
        Callers must validate the source scope before exposing
        the returned names to dependent scopes.
        """

        if not isinstance(statement, exp.Select):
            raise SQLOutputResolutionError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "A SELECT expression is required.",
            )

        if not statement.expressions:
            raise SQLOutputResolutionError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Intermediate queries require output columns.",
            )

        names: list[str] = []
        seen: set[str] = set()

        try:

            for projection in statement.expressions:

                name = self._resolve_projection_name(
                    projection
                )

                if name in seen:
                    raise SQLOutputResolutionError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Duplicate intermediate output names "
                        "are prohibited.",
                    )

                seen.add(name)
                names.append(name)

            return tuple(names)

        except SQLOutputResolutionError:
            raise

        except RecursionError:
            raise SQLOutputResolutionError(
                SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                "Intermediate output resolution exceeds "
                "complexity limits.",
            ) from None

        except Exception:
            raise SQLOutputResolutionError(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "Unable to resolve intermediate output names.",
            ) from None
