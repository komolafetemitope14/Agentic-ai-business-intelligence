import re
import unicodedata

from backend.app.schemas.database import DatabaseSchema


class SchemaSecurityError(Exception):
    """Raised when database metadata violates the security policy."""


class SchemaSecurityService:
    """Validate database identifiers before AI context generation."""

    MAX_IDENTIFIER_LENGTH = 128

    TABLE_NAME_PATTERN = re.compile(
        r"[A-Za-z_][A-Za-z0-9_]*"
    )

    ALLOWED_COLUMN_CATEGORIES = frozenset({
        "Lu",
        "Ll",
        "Lt",
        "Lm",
        "Lo",
        "Nd",
        "Nl",
        "No",
        "Mn",
        "Mc",
        "Me",
        "Sc",
    })

    def _validate_common_identifier(
        self,
        identifier: str
    ) -> None:
        """Apply common identifier security restrictions."""

        if not isinstance(identifier, str):
            raise SchemaSecurityError(
                "Database identifier must be a string."
            )

        if not identifier or not identifier.strip():
            raise SchemaSecurityError(
                "Database identifier cannot be empty."
            )

        if len(identifier) > self.MAX_IDENTIFIER_LENGTH:
            raise SchemaSecurityError(
                "Database identifier exceeds the maximum length."
            )

        if identifier != identifier.strip():
            raise SchemaSecurityError(
                "Database identifier contains surrounding whitespace."
            )

        if any(
            unicodedata.category(character).startswith("C")
            for character in identifier
        ):
            raise SchemaSecurityError(
                "Database identifier contains unsupported characters."
            )

    def validate_table_name(
        self,
        table_name: str
    ) -> None:
        """Validate a table name against the application policy."""

        self._validate_common_identifier(table_name)

        if not self.TABLE_NAME_PATTERN.fullmatch(table_name):
            raise SchemaSecurityError(
                "Table name violates the identifier security policy."
            )

    def validate_column_name(
        self,
        column_name: str
    ) -> None:
        """Validate a column name against the application policy."""

        self._validate_common_identifier(column_name)

        for character in column_name:

            if character in (" ", "_"):
                continue

            category = unicodedata.category(character)

            if category not in self.ALLOWED_COLUMN_CATEGORIES:
                raise SchemaSecurityError(
                    "Column name violates the identifier security policy."
                )

    def validate_schema(
        self,
        schema: DatabaseSchema
    ) -> None:
        """Validate all table and column identifiers."""

        if not isinstance(schema, DatabaseSchema):
            raise SchemaSecurityError(
                "A validated database schema is required."
            )

        for table in schema.tables:

            self.validate_table_name(
                table.table_name
            )

            for column in table.columns:

                self.validate_column_name(
                    column.column_name
                )
