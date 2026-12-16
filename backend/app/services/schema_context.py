from backend.app.schemas.database import DatabaseSchema


class SchemaContextError(Exception):
    """Raised when schema context generation fails."""


class SchemaContextService:
    """Convert validated database metadata into LLM context."""

    DEFAULT_MAX_CONTEXT_CHARACTERS = 20_000

    def __init__(
        self,
        max_context_characters: int = DEFAULT_MAX_CONTEXT_CHARACTERS
    ):
        if (
            type(max_context_characters) is not int
            or max_context_characters <= 0
        ):
            raise SchemaContextError(
                "Maximum context characters must be a positive integer."
            )

        self._max_context_characters = max_context_characters

    def build_context(
        self,
        schema: DatabaseSchema
    ) -> str:
        """Serialize database metadata for language model consumption."""

        if not isinstance(schema, DatabaseSchema):
            raise SchemaContextError(
                "A validated database schema is required."
            )

        if not schema.tables:
            raise SchemaContextError(
                "Database schema contains no tables."
            )

        try:
            context = schema.model_dump_json()

        except Exception:
            raise SchemaContextError(
                "Unable to serialize database schema."
            ) from None

        if len(context) > self._max_context_characters:
            raise SchemaContextError(
                "Database schema exceeds the maximum context size."
            )

        return context
