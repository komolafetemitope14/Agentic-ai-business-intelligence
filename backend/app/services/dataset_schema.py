from dataclasses import dataclass
from pathlib import Path

from backend.app.schemas.database import DatabaseSchema

from backend.app.services.ingestion import (
    DataIngestionService,
)

from backend.app.services.database import (
    DatabaseService,
)

from backend.app.services.schema_discovery import (
    SchemaDiscoveryService,
)

from backend.app.services.schema_security import (
    SchemaSecurityService,
)

from backend.app.services.schema_context import (
    SchemaContextService,
)


@dataclass(frozen=True)
class DatasetSchemaResult:
    """Represent the schema and AI context of a dataset."""

    schema: DatabaseSchema
    context: str


class DatasetSchemaService:
    """Coordinate secure dataset schema preparation."""

    def __init__(self):
        self.ingestion = DataIngestionService()
        self.security = SchemaSecurityService()
        self.context_service = SchemaContextService()

    def prepare_database(
        self,
        database: DatabaseService
    ) -> DatasetSchemaResult:
        """Prepare validated context from an existing database."""

        discovery = SchemaDiscoveryService(database)

        schema = discovery.discover_database()

        self.security.validate_schema(schema)

        context = self.context_service.build_context(
            schema
        )

        return DatasetSchemaResult(
            schema=schema,
            context=context
        )

    def prepare_dataset(
        self,
        file_path: str | Path
    ) -> DatasetSchemaResult:
        """Prepare validated context from a CSV dataset."""

        dataframe = self.ingestion.load_csv(
            file_path
        )

        with DatabaseService() as database:

            database.create_table(
                table_name="sales",
                dataframe=dataframe
            )

            return self.prepare_database(
                database
            )
