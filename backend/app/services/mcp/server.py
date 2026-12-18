from collections.abc import Callable
from contextlib import AbstractContextManager

import pandas as pd

from mcp.server import MCPServer

from pydantic import (
    StrictBool,
    StrictStr,
)

from backend.app.schemas.agent_tools import (
    ToolExecutionResult,
)

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)

from backend.app.services.llm.base import (
    LLMProvider,
)


def build_mcp_server(
    dataset_id: str,
    dataframe: pd.DataFrame,
    *,
    allow_external_ai: bool = False,
    allow_knowledge: bool = False,
    provider_factory: Callable[
        [],
        AbstractContextManager[LLMProvider],
    ] | None = None,
) -> MCPServer:
    """Expose approved dataset-scoped business tools."""

    registry = build_agent_registry(
        dataset_id=dataset_id,
        dataframe=dataframe,
        allow_external_ai=allow_external_ai,
        allow_knowledge=allow_knowledge,
        provider_factory=provider_factory,
    )

    server = MCPServer(
        "Agentic BI"
    )

    @server.tool()
    def inspect_dataset_schema() -> ToolExecutionResult:
        """Inspect the active dataset's column information."""

        return registry.execute(
            "inspect_dataset_schema",
            {},
        )

    @server.tool()
    def get_business_metrics() -> ToolExecutionResult:
        """Calculate the main business performance metrics."""

        return registry.execute(
            "get_business_metrics",
            {},
        )

    @server.tool()
    def get_regional_revenue() -> ToolExecutionResult:
        """Rank sales regions by total revenue."""

        return registry.execute(
            "get_regional_revenue",
            {},
        )

    @server.tool()
    def get_product_revenue() -> ToolExecutionResult:
        """Rank products by total revenue."""

        return registry.execute(
            "get_product_revenue",
            {},
        )

    if allow_knowledge:

        @server.tool()
        def retrieve_business_knowledge(
            question: StrictStr,
        ) -> ToolExecutionResult:
            """Retrieve relevant business document excerpts."""

            return registry.execute(
                "retrieve_business_knowledge",
                {
                    "question": question,
                },
            )

    if allow_external_ai:

        @server.tool()
        def analyze_dataset(
            question: StrictStr,
            include_examples: StrictBool = False,
            use_knowledge: StrictBool = False,
        ) -> ToolExecutionResult:
            """Analyze a business question using validated SQL."""

            return registry.execute(
                "analyze_dataset",
                {
                    "question": question,
                    "include_examples": include_examples,
                    "use_knowledge": use_knowledge,
                },
            )

    return server
