from sqlglot import exp

from backend.app.schemas.sql_validation import (
    SQLValidationErrorCode,
)
from backend.app.services.sql_column_validator import (
    SQLColumnValidationError,
)


class SQLSafetyPolicy:
    """Restrict SQL to supported analytical expressions."""

    MAX_AST_NODES = 500
    MAX_AST_DEPTH = 40
    MAX_SELECTS = 8
    MAX_JOINS = 4
    MAX_CTES = 5
    MAX_LIMIT = 1000
    MAX_OFFSET = 10000

    ALLOWED_FUNCTIONS = frozenset({
        "SUM",
        "AVG",
        "COUNT",
        "MIN",
        "MAX",
        "ROUND",
        "ABS",
        "CEIL",
        "FLOOR",
        "COALESCE",
        "NULLIF",
        "CAST",
        "TRY_CAST",
        "LOWER",
        "UPPER",
        "TRIM",
        "LENGTH",
        "CONCAT",
        "SUBSTRING",
        "DATE_TRUNC",
        "DATE_PART",
        "EXTRACT",
        "YEAR",
        "MONTH",
        "DAY",
        "ROW_NUMBER",
        "RANK",
        "DENSE_RANK",
        "LAG",
        "LEAD",
        "STDDEV",
        "STDDEV_POP",
        "STDDEV_SAMP",
        "VARIANCE",
        "VAR_POP",
        "VAR_SAMP",
        "IF",
        "CASE",
    })

    ALLOWED_EXPRESSIONS = frozenset({
        "Select",
        "From",
        "Table",
        "TableAlias",
        "Identifier",
        "Column",
        "Alias",
        "Literal",
        "Null",
        "Boolean",
        "Star",
        "Distinct",
        "Where",
        "Group",
        "Having",
        "Qualify",
        "Order",
        "Ordered",
        "Limit",
        "Offset",
        "Join",
        "With",
        "CTE",
        "Subquery",
        "Paren",
        "Add",
        "Sub",
        "Mul",
        "Div",
        "Mod",
        "Neg",
        "EQ",
        "NEQ",
        "GT",
        "GTE",
        "LT",
        "LTE",
        "And",
        "Or",
        "Not",
        "Is",
        "In",
        "Between",
        "Like",
        "ILike",
        "Case",
        "If",
        "DataType",
        "DataTypeParam",
        "Window",
        "WindowSpec",
        "Filter",
        "Interval",
        "Var",
    })

    ALLOWED_SELECT_ARGS = frozenset({
        "expressions",
        "from_",
        "where",
        "group",
        "having",
        "qualify",
        "order",
        "limit",
        "offset",
        "joins",
        "with_",
        "distinct",
    })

    ALLOWED_TABLE_ARGS = frozenset({
        "this",
        "alias",
    })

    EXTERNAL_FUNCTIONS = frozenset({
        "READ_CSV",
        "READ_CSV_AUTO",
        "READ_PARQUET",
        "PARQUET_SCAN",
        "READ_JSON",
        "READ_JSON_AUTO",
        "READ_TEXT",
        "READ_BLOB",
        "GLOB",
        "SQLITE_SCAN",
        "POSTGRES_SCAN",
        "MYSQL_SCAN",
        "QUERY",
        "QUERY_TABLE",
        "GETENV",
    })

    def _reject(
        self,
        code: SQLValidationErrorCode,
        message: str,
    ) -> None:
        raise SQLColumnValidationError(code, message)

    def _validate_function(
        self,
        node: exp.Func,
    ) -> None:
        if isinstance(node, exp.Anonymous):
            name = node.name.upper()
        else:
            name = node.sql_name().upper()

        if name in self.EXTERNAL_FUNCTIONS:
            self._reject(
                SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS,
                "External resource functions are prohibited.",
            )

        if (
            isinstance(node, exp.Anonymous)
            or name not in self.ALLOWED_FUNCTIONS
        ):
            self._reject(
                SQLValidationErrorCode.PROHIBITED_FUNCTION,
                "SQL function is not permitted.",
            )

    def _validate_integer_clause(
        self,
        node: exp.Expression,
        maximum: int,
    ) -> None:
        value = node.args.get("expression")

        if (
            not isinstance(value, exp.Literal)
            or not value.is_int
        ):
            self._reject(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "LIMIT and OFFSET require integer literals.",
            )

        number = int(value.this)

        if number < 0 or number > maximum:
            self._reject(
                SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                "LIMIT or OFFSET exceeds policy bounds.",
            )

    def _validate_structure(
        self,
        node: exp.Expression,
    ) -> None:
        if isinstance(node, exp.Func):
            self._validate_function(node)

        elif type(node).__name__ not in self.ALLOWED_EXPRESSIONS:
            self._reject(
                SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                "SQL expression is not permitted.",
            )

        if isinstance(node, exp.Select):
            if not node.expressions:
                self._reject(
                    SQLValidationErrorCode.INVALID_SQL,
                    "SELECT must contain at least one projection.",
                )

            if any(
                value
                for key, value in node.args.items()
                if key not in self.ALLOWED_SELECT_ARGS
            ):
                self._reject(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported SELECT modifier.",
                )

        if isinstance(node, exp.Table):
            if not isinstance(node.this, exp.Identifier):
                self._reject(
                    SQLValidationErrorCode.EXTERNAL_RESOURCE_ACCESS,
                    "External table sources are prohibited.",
                )

            if any(
                value
                for key, value in node.args.items()
                if key not in self.ALLOWED_TABLE_ARGS
            ):
                self._reject(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Unsupported table modifier.",
                )

        if isinstance(node, exp.Join):
            if (
                not node.args.get("on")
                or node.args.get("using")
                or node.args.get("method")
                or str(node.args.get("kind") or "").upper()
                == "CROSS"
            ):
                self._reject(
                    SQLValidationErrorCode.UNSUPPORTED_EXPRESSION,
                    "Only explicit conditional joins are supported.",
                )

        if isinstance(node, exp.Limit):
            self._validate_integer_clause(
                node,
                self.MAX_LIMIT,
            )

        if isinstance(node, exp.Offset):
            self._validate_integer_clause(
                node,
                self.MAX_OFFSET,
            )

    def validate(
        self,
        statement: exp.Expression,
    ) -> None:
        if not isinstance(statement, exp.Select):
            self._reject(
                SQLValidationErrorCode.PROHIBITED_OPERATION,
                "Only SELECT queries are permitted.",
            )

        stack = [(statement, 1)]

        nodes = 0
        selects = 0
        joins = 0
        ctes = 0

        while stack:
            node, depth = stack.pop()

            nodes += 1
            selects += isinstance(node, exp.Select)
            joins += isinstance(node, exp.Join)
            ctes += isinstance(node, exp.CTE)

            if (
                nodes > self.MAX_AST_NODES
                or depth > self.MAX_AST_DEPTH
                or selects > self.MAX_SELECTS
                or joins > self.MAX_JOINS
                or ctes > self.MAX_CTES
            ):
                self._reject(
                    SQLValidationErrorCode.QUERY_COMPLEXITY_EXCEEDED,
                    "SQL candidate exceeds complexity limits.",
                )

            self._validate_structure(node)

            for child in node.iter_expressions():
                stack.append((child, depth + 1))
