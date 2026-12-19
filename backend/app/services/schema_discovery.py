from pydantic import ValidationError

from backend.app.schemas.database import (
    ColumnSchema,
    TableSchema,
    DatabaseSchema,
)

from backend.app.services.database import (
    DatabaseError,
    DatabaseService,
)


class SchemaDiscoveryError(Exception):
    """Raised when database schema discovery fails."""


class SchemaDiscoveryService:
    """Discover and validate database schema metadata."""

    def __init__(
        self,
        database: DatabaseService
    ):
        self._database = database

    def discover_table(
        self,
        table_name: str
    ) -> TableSchema:
        """Discover the structure of an individual table."""

        try:
            raw_columns = (
                self._database.get_table_schema(
                    table_name
                )
            )

            columns = tuple(
                ColumnSchema.model_validate(column)
                for column in raw_columns
            )

            return TableSchema(
                table_name=table_name,
                columns=columns
            )

        except DatabaseError:
            raise SchemaDiscoveryError(
                "Unable to discover table schema."
            ) from None

        except ValidationError:
            raise SchemaDiscoveryError(
                "Invalid table schema metadata."
            ) from None

    def discover_database(self) -> DatabaseSchema:
        """Discover the structure of available tables."""

        try:
            table_names = self._database.list_tables()

        except DatabaseError:
            raise SchemaDiscoveryError(
                "Unable to discover database tables."
            ) from None

        tables = tuple(
            self.discover_table(table_name)
            for table_name in sorted(
                table_names,
                key=str.casefold
            )
        )

        try:
            return DatabaseSchema(
                dialect="duckdb",
                tables=tables
            )

        except ValidationError:
            raise SchemaDiscoveryError(
                "Invalid database schema metadata."
            ) from None
