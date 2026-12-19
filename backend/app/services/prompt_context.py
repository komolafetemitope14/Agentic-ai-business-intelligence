"""Prepare validated database context for AI prompts."""

import json

from backend.app.schemas.database import DatabaseSchema

from backend.app.services.schema_context import (
    SchemaContextService,
)

from backend.app.services.schema_security import (
    SchemaSecurityService,
)


class PromptContextService:
    """Adapt database metadata for prompt construction."""

    def __init__(
        self,
        context_service: SchemaContextService | None = None
    ):
        self._security = SchemaSecurityService()

        self._context_service = (
            context_service
            if context_service is not None
            else SchemaContextService()
        )

    def build_schema_context(
        self,
        schema: DatabaseSchema
    ) -> dict:
        """Return validated schema metadata as a JSON-compatible object."""

        self._security.validate_schema(schema)

        serialized_context = (
            self._context_service.build_context(schema)
        )

        return json.loads(serialized_context)
