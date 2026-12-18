from math import isfinite

from backend.app.schemas.agent_report import (
    AgentReport,
    ReportFinding,
    ReportRecommendation,
)

from backend.app.schemas.agent_workflow import (
    AgentRunResult,
)


class AgentReportBuilder:
    """Build evidence-linked reports from tool results."""

    @staticmethod
    def _number(value) -> str | None:

        if isinstance(value, bool):

            return None

        if not isinstance(
            value,
            (int, float),
        ):

            return None

        if not isfinite(value):

            return None

        return (
            f"{value:,.2f}"
            .rstrip("0")
            .rstrip(".")
        )

    @classmethod
    def _display_value(
        cls,
        value,
    ) -> str:

        if value is None:

            return "missing"

        if isinstance(value, bool):

            return str(value)

        number = cls._number(value)

        if number is not None:

            return number

        if isinstance(value, str):

            return value[:120]

        return "unavailable"

    def build(
        self,
        workflow: AgentRunResult,
    ) -> AgentReport:

        findings = []

        recommendations = []

        limitations = []

        for index, result in enumerate(
            workflow.results,
            start=1,
        ):

            if result.status != "success":

                limitations.append(
                    f"Step {index}: {result.message}"
                )

                continue

            data = result.data or {}

            headline = None

            detail = None

            recommendation = None

            if result.tool_name == "get_business_metrics":

                metrics = data.get(
                    "metrics",
                    {},
                )

                labels = {
                    "total_revenue": "Total revenue",
                    "total_profit": "Total profit",
                    "total_orders": "Total orders",
                    "total_units_sold": "Units sold",
                    "average_order_value": "Average order value",
                    "profit_margin": "Profit margin",
                }

                observations = []

                if isinstance(metrics, dict):

                    for key, label in labels.items():

                        value = self._number(
                            metrics.get(key)
                        )

                        if value is None:

                            continue

                        if key == "profit_margin":

                            value += "%"

                        observations.append(
                            f"{label}: {value}"
                        )

                if observations:

                    headline = (
                        "Overall business performance"
                    )

                    detail = (
                        "; ".join(observations)
                        + "."
                    )

                    recommendation = (
                        "Compare these indicators against "
                        "approved business targets and "
                        "previous reporting periods."
                    )

            elif result.tool_name in (
                "get_regional_revenue",
                "get_product_revenue",
            ):

                regional = (
                    result.tool_name
                    == "get_regional_revenue"
                )

                key = (
                    "revenue_by_region"
                    if regional
                    else "revenue_by_product"
                )

                label = (
                    "region"
                    if regional
                    else "product"
                )

                rows = data.get(key)

                if (
                    isinstance(rows, list)
                    and rows
                    and isinstance(rows[0], dict)
                ):

                    first = rows[0]

                    name = first.get(label)

                    revenue = self._number(
                        first.get("total_revenue")
                    )

                    if (
                        isinstance(name, str)
                        and revenue is not None
                    ):

                        headline = (
                            f"Leading revenue {label}"
                        )

                        detail = (
                            f"{name[:120]} ranks first "
                            f"in the returned {label} "
                            f"revenue results at {revenue}."
                        )

                        recommendation = (
                            f"Review the revenue distribution "
                            f"across each {label} and investigate "
                            "differences before making "
                            "operational decisions."
                        )

                if data.get("truncated") is True:

                    limitations.append(
                        f"Step {index}: The grouped revenue "
                        "results were truncated."
                    )

            elif result.tool_name == "inspect_dataset_schema":

                row_count = self._number(
                    data.get("row_count")
                )

                if row_count is not None:

                    headline = (
                        "Dataset inspection"
                    )

                    detail = (
                        f"The active dataset contains "
                        f"{row_count} records."
                    )

            elif result.tool_name == "retrieve_business_knowledge":

                sources = data.get("sources")

                if (
                    isinstance(sources, list)
                    and sources
                ):

                    headline = (
                        "Relevant business knowledge"
                    )

                    detail = (
                        f"Retrieved {len(sources)} "
                        "business knowledge excerpts. "
                        "Review the source documents "
                        "before applying policy conclusions."
                    )

            elif result.tool_name == "analyze_dataset":

                execution = data.get(
                    "execution"
                )

                if isinstance(
                    execution,
                    dict,
                ):

                    row_count = self._number(
                        execution.get("row_count")
                    )

                    if row_count is not None:

                        headline = (
                            "Validated analytical query"
                        )

                        detail = (
                            f"The database returned "
                            f"{row_count} rows."
                        )

                        columns = execution.get(
                            "columns",
                            [],
                        )

                        rows = execution.get(
                            "rows",
                            [],
                        )

                        if (
                            isinstance(columns, list)
                            and isinstance(rows, list)
                        ):

                            previews = []

                            for row in rows[:3]:

                                if not isinstance(
                                    row,
                                    list,
                                ):

                                    continue

                                values = [
                                    (
                                        f"{str(column)[:80]}: "
                                        f"{self._display_value(value)}"
                                    )
                                    for column, value in zip(
                                        columns[:5],
                                        row[:5],
                                    )
                                ]

                                if values:

                                    previews.append(
                                        ", ".join(values)
                                    )

                            if previews:

                                detail += (
                                    " Returned value preview: "
                                    + "; ".join(previews)
                                    + "."
                                )

                            if (
                                len(rows) > 3
                                or len(columns) > 5
                            ):

                                limitations.append(
                                    f"Step {index}: The report "
                                    "shows only a preview of "
                                    "the full query results."
                                )

                    if execution.get(
                        "truncated"
                    ) is True:

                        limitations.append(
                            f"Step {index}: Query results "
                            "were truncated."
                        )

            if headline and detail:

                findings.append(
                    ReportFinding(
                        source_step=index,
                        tool_name=result.tool_name,
                        headline=headline,
                        detail=detail,
                    )
                )

                if recommendation:

                    recommendations.append(
                        ReportRecommendation(
                            source_step=index,
                            recommendation=recommendation,
                        )
                    )

            else:

                limitations.append(
                    f"Step {index}: No reportable "
                    "finding was extracted."
                )

        if (
            workflow.executed_steps
            < workflow.planned_steps
        ):

            limitations.append(
                "The workflow stopped before all "
                "planned steps were executed."
            )

        limitations.append(
            "The findings reflect the supplied dataset. "
            "Currency, reporting period and business "
            "targets should not be assumed."
        )

        if not findings:

            status = "unavailable"

            summary = (
                "No verified analytical findings "
                "were available."
            )

        else:

            status = (
                "complete"
                if (
                    workflow.status == "success"
                    and len(findings)
                    == workflow.successful_steps
                )
                else "partial"
            )

            primary = next(
                (
                    finding
                    for finding in findings
                    if finding.tool_name
                    == "get_business_metrics"
                ),
                findings[0],
            )

            summary = (
                primary.detail
                + f" The report contains "
                f"{len(findings)} evidence-linked findings."
            )

        return AgentReport(
            status=status,
            objective=workflow.plan.objective,
            executive_summary=summary,
            findings=tuple(findings),
            recommendations=tuple(
                recommendations
            ),
            limitations=tuple(
                limitations
            ),
        )
