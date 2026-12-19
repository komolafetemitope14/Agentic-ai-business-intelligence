from collections.abc import Callable
from contextlib import AbstractContextManager

import pandas as pd

from backend.app.schemas.agent_tools import (
    EmptyToolArguments,
    ToolOutcome,
)

from backend.app.services.agent.business_tools import (
    BusinessTools,
)

from backend.app.services.agent.tool_registry import (
    ToolRegistry,
    ToolSpec,
)

from backend.app.services.analytics import (
    AnalyticsService,
)

from backend.app.services.database import (
    DatabaseService,
)

from backend.app.services.llm.base import (
    LLMProvider,
)

from backend.app.services.validation import (
    DatasetValidationError,
    DatasetValidationService,
)


class AnalyticsTools:
    """Expose existing deterministic business analytics."""

    MAX_GROUPS = 100

    def __init__(
        self,
        dataframe: pd.DataFrame,
    ) -> None:

        self._dataframe = dataframe

    def tool_specs(
        self,
    ) -> tuple[ToolSpec, ...]:

        return (
            ToolSpec(
                name="get_business_metrics",
                description=(
                    "Calculate total revenue, profit, "
                    "orders, units sold, average order "
                    "value and profit margin."
                ),
                arguments=EmptyToolArguments,
                handler=self.get_business_metrics,
            ),
            ToolSpec(
                name="get_regional_revenue",
                description=(
                    "Rank sales regions by total revenue."
                ),
                arguments=EmptyToolArguments,
                handler=self.get_regional_revenue,
            ),
            ToolSpec(
                name="get_product_revenue",
                description=(
                    "Rank products by total revenue."
                ),
                arguments=EmptyToolArguments,
                handler=self.get_product_revenue,
            ),
        )

    def _execute_analysis(
        self,
        analysis_type: str,
        required_columns: set[str],
        numeric_columns: set[str],
    ) -> ToolOutcome:

        try:

            dataframe = DatasetValidationService().validate(
                dataframe=self._dataframe,
                required_columns=required_columns,
                numeric_columns=numeric_columns,
            )

        except DatasetValidationError:

            return ToolOutcome(
                status="error",
                message=(
                    "The dataset does not contain valid "
                    "columns for this analysis."
                ),
                error_code="invalid_dataset",
            )

        with DatabaseService() as database:

            database.create_table(
                "sales",
                dataframe,
            )

            analytics = AnalyticsService(
                database
            )

            if analysis_type == "metrics":

                return ToolOutcome(
                    status="success",
                    message=(
                        "Business metrics calculated."
                    ),
                    data={
                        "metrics": (
                            analytics.get_sales_summary()
                        ),
                    },
                )

            if analysis_type == "revenue_by_region":

                rows = (
                    analytics.get_revenue_by_region()
                )

            elif analysis_type == "revenue_by_product":

                rows = (
                    analytics.get_revenue_by_product()
                )

            else:

                raise ValueError(
                    "Unsupported analysis type."
                )

        return ToolOutcome(
            status="success",
            message="Revenue analysis completed.",
            data={
                analysis_type: rows[:self.MAX_GROUPS],
                "total_groups": len(rows),
                "truncated": (
                    len(rows) > self.MAX_GROUPS
                ),
            },
        )

    def get_business_metrics(
        self,
        arguments: EmptyToolArguments,
    ) -> ToolOutcome:

        return self._execute_analysis(
            analysis_type="metrics",
            required_columns={
                "order_id",
                "revenue",
                "profit",
                "quantity",
            },
            numeric_columns={
                "revenue",
                "profit",
                "quantity",
            },
        )

    def get_regional_revenue(
        self,
        arguments: EmptyToolArguments,
    ) -> ToolOutcome:

        return self._execute_analysis(
            analysis_type="revenue_by_region",
            required_columns={
                "region",
                "revenue",
            },
            numeric_columns={
                "revenue",
            },
        )

    def get_product_revenue(
        self,
        arguments: EmptyToolArguments,
    ) -> ToolOutcome:

        return self._execute_analysis(
            analysis_type="revenue_by_product",
            required_columns={
                "product",
                "revenue",
            },
            numeric_columns={
                "revenue",
            },
        )


def build_agent_registry(
    dataset_id: str,
    dataframe: pd.DataFrame,
    *,
    allow_external_ai: bool = False,
    allow_knowledge: bool = False,
    provider_factory: Callable[
        [],
        AbstractContextManager[LLMProvider],
    ] | None = None,
) -> ToolRegistry:
    """Build the combined registry for one dataset."""

    registry = BusinessTools(
        dataset_id=dataset_id,
        dataframe=dataframe,
        allow_external_ai=allow_external_ai,
        allow_knowledge=allow_knowledge,
        provider_factory=provider_factory,
    ).build_registry()

    analytics = AnalyticsTools(
        dataframe
    )

    return registry.with_tools(
        analytics.tool_specs()
    )
