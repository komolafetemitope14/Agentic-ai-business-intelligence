from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

from backend.app.schemas.database import DatabaseSchema
from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
)
from backend.app.services.sql_column_validator import (
    SQLColumnValidationError,
    SQLColumnValidator,
)
from backend.app.services.sql_output_resolver import (
    SQLOutputResolutionError,
    SQLOutputResolver,
)


class SQLMultiScopeValidator(SQLColumnValidator):
    """Authorize columns across supported SQL query scopes."""

    SUPPORTED_SCOPE_TYPES = frozenset(
        {
            "ROOT",
            "CTE",
            "DERIVED_TABLE",
        }
    )

    def __init__(self) -> None:
        super().__init__()

        self._output_resolver = SQLOutputResolver()

    def _normalize_statement(
        self,
        statement: exp.Expression,
    ) -> exp.Expression:
        normalized = statement.copy()

        for identifier in normalized.find_all(exp.Identifier):
            identifier.set(
                "this",
                self._normalize_identifier(identifier.this),
            )

        return normalized

    def _validate_multi_scope_structure(
        self,
        statement: exp.Expression,
        schema_mapping: dict[str, dict[str, str]],
    ) -> None:
        for node in statement.walk():

            if isinstance(node, exp.Lateral):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Lateral queries are unsupported.",
                )

            if isinstance(node, exp.CTE):

                name = self._normalize_identifier(
                    node.alias_or_name
                )

                if name in schema_mapping:
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "CTE names cannot shadow physical tables.",
                    )

            if isinstance(node, exp.TableAlias):

                if node.args.get("columns"):
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Source column renaming is unsupported.",
                    )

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

            if isinstance(node, exp.With):

                names = [
                    self._normalize_identifier(
                        cte.alias_or_name
                    )
                    for cte in node.expressions
                ]

                if len(names) != len(set(names)):
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Duplicate CTE names are prohibited.",
                    )

    def _discover_scopes(
        self,
        statement: exp.Expression,
    ) -> list[Scope]:
        scopes = list(traverse_scope(statement))

        if not scopes:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Unable to discover query scopes.",
            )

        if scopes[-1].expression is not statement:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "Unable to establish the root query scope.",
            )

        discovered_selects = {
            id(scope.expression)
            for scope in scopes
        }

        original_selects = {
            id(select)
            for select in statement.find_all(exp.Select)
        }

        if discovered_selects != original_selects:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "SQL contains unresolved query scopes.",
            )

        for scope in scopes:

            if not isinstance(scope.expression, exp.Select):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Only SELECT query scopes are supported.",
                )

            if (
                scope.scope_type.name
                not in self.SUPPORTED_SCOPE_TYPES
            ):
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported nested query scope.",
                )

            if scope.outer_columns:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "External output renaming is unsupported.",
                )

        return scopes

    def _get_local_columns(
        self,
        statement: exp.Select,
    ) -> list[exp.Column]:
        columns = []

        for column in statement.find_all(exp.Column):

            current = column.parent

            while (
                current is not None
                and not isinstance(current, exp.Select)
            ):
                current = current.parent

            if current is statement:
                columns.append(column)

        return columns

    def _resolve_scope_sources(
        self,
        scope: Scope,
        schema_mapping: dict[str, dict[str, str]],
        validated_outputs: dict[int, tuple[str, ...]],
    ) -> dict[str, set[str]]:
        source_columns: dict[str, set[str]] = {}

        for alias, (_, source) in (
            scope.selected_sources.items()
        ):

            normalized_alias = self._normalize_identifier(
                alias
            )

            if normalized_alias in source_columns:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Duplicate source aliases are prohibited.",
                )

            if isinstance(source, exp.Table):

                table_name = self._normalize_identifier(
                    source.name
                )

                if table_name not in schema_mapping:
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNAUTHORIZED_TABLE,
                        "Scope references an unauthorized table.",
                    )

                source_columns[normalized_alias] = set(
                    schema_mapping[table_name]
                )

            elif isinstance(source, Scope):

                source_id = id(source)

                if source_id not in validated_outputs:
                    raise SQLColumnValidationError(
                        SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                        "Intermediate source has not been authorized.",
                    )

                source_columns[normalized_alias] = set(
                    validated_outputs[source_id]
                )

            else:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported query scope source.",
                )

        return source_columns

    def _audit_scope_columns(
        self,
        scope: Scope,
        source_columns: dict[str, set[str]],
        *,
        qualified: bool,
    ) -> None:
        statement = scope.expression

        if qualified:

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

        else:

            output_names = self._get_original_output_names(
                statement
            )

        for column in self._get_local_columns(statement):

            name = self._normalize_identifier(
                column.name
            )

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
                        "Scope references an unauthorized column.",
                    )

                continue

            if qualified:

                if self._is_order_by_alias(
                    column,
                    statement,
                    output_names,
                ):
                    continue

                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                    "Qualified scope contains an unresolved column.",
                )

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
                    "Scope contains an ambiguous column.",
                )

            if self._is_supported_original_alias(
                column,
                statement,
                output_names,
            ):
                continue

            raise SQLColumnValidationError(
                SQLValidationErrorCode.UNAUTHORIZED_COLUMN,
                "Original scope contains an unauthorized column.",
            )

    def _audit_scopes(
        self,
        statement: exp.Expression,
        schema_mapping: dict[str, dict[str, str]],
        *,
        qualified: bool,
    ) -> tuple[tuple[str, ...], ...]:
        scopes = self._discover_scopes(statement)

        validated_outputs: dict[
            int, tuple[str, ...]
        ] = {}

        intermediate_contracts: list[
            tuple[str, ...]
        ] = []

        for scope in scopes:

            source_columns = self._resolve_scope_sources(
                scope,
                schema_mapping,
                validated_outputs,
            )

            self._audit_scope_columns(
                scope,
                source_columns,
                qualified=qualified,
            )

            if scope.expression is statement:
                continue

            outputs = self._output_resolver.resolve(
                scope.expression
            )

            validated_outputs[id(scope)] = outputs

            intermediate_contracts.append(outputs)

        return tuple(intermediate_contracts)

    def validate(
        self,
        statement: exp.Expression,
        schema: DatabaseSchema,
    ) -> None:
        """Authorize supported scopes without executing SQL."""

        self._operation_validator.validate(statement)

        self._table_validator.validate(statement, schema)

        try:

            schema_mapping = self._build_schema_mapping(
                schema
            )

            normalized = self._normalize_statement(
                statement
            )

            self._validate_multi_scope_structure(
                normalized,
                schema_mapping,
            )

            original_contracts = self._audit_scopes(
                normalized,
                schema_mapping,
                qualified=False,
            )

            qualified = self._qualify_statement(
                normalized,
                schema_mapping,
            )

            self._operation_validator.validate(qualified)

            self._table_validator.validate(
                qualified,
                schema,
            )

            self._validate_multi_scope_structure(
                qualified,
                schema_mapping,
            )

            qualified_contracts = self._audit_scopes(
                qualified,
                schema_mapping,
                qualified=True,
            )

            if original_contracts != qualified_contracts:
                raise SQLColumnValidationError(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Intermediate output contracts changed "
                    "during qualification.",
                )

        except SQLColumnValidationError:
            raise

        except SQLOutputResolutionError as error:
            raise SQLColumnValidationError(
                error.code,
                error.message,
            ) from None

        except RecursionError:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                "Multi-scope authorization exceeds "
                "complexity limits.",
            ) from None

        except Exception:
            raise SQLColumnValidationError(
                SQLValidationErrorCode.VALIDATION_FAILED,
                "Unable to complete multi-scope authorization.",
            ) from None
