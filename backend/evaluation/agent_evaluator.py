import asyncio

from collections import Counter

from dataclasses import dataclass

from time import perf_counter

import pandas as pd

from mcp import Client

from backend.evaluation.benchmark import (
    AgentBenchmarkCase,
    BenchmarkSuite,
)

from backend.evaluation.sql_evaluator import (
    compare_sql_result,
    scalar_matches,
)

from backend.app.schemas.agent_planning import (
    AgentPlanningResult,
    PlanningMetadata,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
    AgentStep,
)

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)

from backend.app.services.agent.workflow import (
    AgentWorkflow,
    AsyncAgentWorkflow,
)

from backend.app.services.agent.report_builder import (
    AgentReportBuilder,
)

from backend.app.services.mcp.server import (
    build_mcp_server,
)

from backend.app.services.mcp.client import (
    MCPToolClient,
)


@dataclass(frozen=True)
class PlanAssessment:

    correct: bool

    selected_tools: tuple[str, ...]

    missing_tools: tuple[str, ...]

    disallowed_tools: tuple[str, ...]

    duplicate_tools: tuple[str, ...]

    required_tool_recall: float

    arguments_valid: bool

    objective_matches: bool


@dataclass(frozen=True)
class WorkflowAssessment:

    execution_success: bool

    tool_results_correct: bool

    evidence_valid: bool

    report_complete: bool

    planned_steps: int

    executed_steps: int

    successful_steps: int

    workflow_latency_ms: float


@dataclass(frozen=True)
class AgentCaseResult:

    case_id: str

    execution_mode: str

    status: str

    reason: str

    latency_ms: float

    plan_assessment: PlanAssessment | None = None

    workflow_assessment: WorkflowAssessment | None = None

    provider: str | None = None

    model: str | None = None

    total_tokens: int | None = None

    planning_latency_ms: float | None = None


def score_plan(
    case: AgentBenchmarkCase,
    plan: AgentPlan,
) -> PlanAssessment:
    """Assess a plan against benchmark tool requirements."""

    selected = tuple(
        step.tool_name
        for step in plan.steps
    )

    selected_set = set(selected)

    required = set(case.required_tools)

    allowed = set(case.allowed_tools)

    missing = tuple(
        sorted(required - selected_set)
    )

    disallowed = tuple(
        sorted(selected_set - allowed)
    )

    duplicates = tuple(
        sorted(
            name
            for name, count in Counter(
                selected
            ).items()
            if count > 1
        )
    )

    recall = (
        len(required.intersection(selected_set))
        / len(required)
    )

    # The deterministic benchmark tools require
    # no supplied arguments.
    arguments_valid = all(
        not step.arguments
        for step in plan.steps
    )

    objective_matches = (
        plan.objective.strip()
        == case.objective.strip()
    )

    correct = (
        not missing
        and not disallowed
        and not duplicates
        and arguments_valid
        and objective_matches
    )

    return PlanAssessment(
        correct=correct,
        selected_tools=selected,
        missing_tools=missing,
        disallowed_tools=disallowed,
        duplicate_tools=duplicates,
        required_tool_recall=recall,
        arguments_valid=arguments_valid,
        objective_matches=objective_matches,
    )


def reference_plan(
    case: AgentBenchmarkCase,
    registry,
) -> AgentPlanningResult:
    """Create a trusted plan for offline workflow replay."""

    return AgentPlanningResult(
        status="ready",
        message="Reference plan prepared.",
        plan=AgentPlan(
            objective=case.objective,
            steps=tuple(
                AgentStep(
                    tool_name=name,
                    arguments={},
                )
                for name in case.required_tools
            ),
        ),
        metadata=PlanningMetadata(
            provider="reference",
            model="fixed-plan",
            total_tokens=None,
            prompt_version="1.0.0",
            prompt_characters=len(case.objective),
            latency_ms=0.0,
        ),
    )


def report_evidence_is_valid(
    workflow,
    report,
) -> bool:
    """Verify that report references resolve to successful tools."""

    results = workflow.results

    referenced_steps = set()

    for finding in report.findings:

        index = finding.source_step

        if not 1 <= index <= len(results):

            return False

        execution = results[index - 1]

        if execution.status != "success":

            return False

        if execution.tool_name != finding.tool_name:

            return False

        referenced_steps.add(index)

    for recommendation in report.recommendations:

        index = recommendation.source_step

        if not 1 <= index <= len(results):

            return False

        if results[index - 1].status != "success":

            return False

    successful_steps = {
        index
        for index, execution in enumerate(
            results,
            start=1,
        )
        if execution.status == "success"
    }

    return (
        bool(successful_steps)
        and successful_steps.issubset(
            referenced_steps
        )
    )


class AgentEvaluator:
    """Evaluate plans, workflows and management reports."""

    def __init__(
        self,
        benchmark: BenchmarkSuite,
        dataframe: pd.DataFrame,
        plan_generator=reference_plan,
    ):

        self._benchmark = benchmark

        self._dataframe = dataframe

        self._planner = plan_generator

        self._dataset_id = "agent-evaluation"

        self._registry = build_agent_registry(
            dataset_id=self._dataset_id,
            dataframe=dataframe,
            allow_external_ai=False,
            allow_knowledge=False,
        )

        self._report_builder = (
            AgentReportBuilder()
        )

        self._sql_cases = {
            case.case_id: case
            for case in benchmark.sql_cases
        }

    @staticmethod
    def _elapsed_ms(started: float) -> float:

        return round(
            (perf_counter() - started) * 1000,
            3,
        )

    def verify_tool_result(
        self,
        result,
    ) -> bool:
        """Compare deterministic tool evidence with ground truth."""

        if result.status != "success":

            return False

        data = result.data

        if not isinstance(data, dict):

            return False

        if result.tool_name == "get_business_metrics":

            metrics = data.get("metrics")

            if not isinstance(metrics, dict):

                return False

            for index in range(1, 7):

                case = self._sql_cases[
                    f"sql-{index:03d}"
                ]

                name = case.expected_columns[0]

                expected = case.expected_rows[0][0]

                if not scalar_matches(
                    expected,
                    metrics.get(name),
                ):

                    return False

            return True

        if result.tool_name in {
            "get_regional_revenue",
            "get_product_revenue",
        }:

            if result.tool_name == "get_regional_revenue":

                case = self._sql_cases["sql-007"]

                key = "revenue_by_region"

                group = "region"

            else:

                case = self._sql_cases["sql-008"]

                key = "revenue_by_product"

                group = "product"

            records = data.get(key)

            if not isinstance(records, list):

                return False

            if not all(
                isinstance(record, dict)
                for record in records
            ):

                return False

            if (
                data.get("total_groups")
                != len(case.expected_rows)
            ):

                return False

            rows = [
                [
                    record.get(group),
                    record.get("total_revenue"),
                ]
                for record in records
            ]

            matched, _ = compare_sql_result(
                case=case,
                columns=[group, "total_revenue"],
                rows=rows,
                truncated=bool(
                    data.get("truncated", False)
                ),
            )

            return matched

        if result.tool_name == "inspect_dataset_schema":

            schema = data.get("schema")

            if not isinstance(schema, dict):

                return False

            tables = schema.get("tables")

            if (
                not isinstance(tables, list)
                or len(tables) != 1
            ):

                return False

            table = tables[0]

            if not isinstance(table, dict):

                return False

            if table.get("table_name") != "sales":

                return False

            columns = table.get("columns")

            if not isinstance(columns, list):

                return False

            if not all(
                isinstance(column, dict)
                for column in columns
            ):

                return False

            names = [
                column.get("column_name")
                for column in columns
            ]

            return (
                names == list(self._dataframe.columns)
                and data.get("row_count")
                == len(self._dataframe)
            )

        # Unknown or unsupported tools cannot
        # receive a passing numerical evaluation.
        return False

    async def _execute(
        self,
        plan,
        mode,
    ):

        if mode == "local":

            return await asyncio.to_thread(
                AgentWorkflow(
                    self._registry
                ).run,
                plan,
            )

        server = build_mcp_server(
            dataset_id=self._dataset_id,
            dataframe=self._dataframe,
            allow_external_ai=False,
            allow_knowledge=False,
        )

        async with Client(
            server,
            read_timeout_seconds=180,
        ) as connection:

            executor = MCPToolClient(
                connection,
                allow_external_ai=False,
                allow_knowledge=False,
            )

            return await AsyncAgentWorkflow(
                executor
            ).run(plan)

    async def evaluate(
        self,
        case: AgentBenchmarkCase,
        mode: str,
    ) -> AgentCaseResult:

        if mode not in {"local", "mcp"}:

            raise ValueError(
                "Unsupported evaluation execution mode."
            )

        started = perf_counter()

        common = {
            "case_id": case.case_id,
            "execution_mode": mode,
        }

        try:

            planning = await asyncio.to_thread(
                self._planner,
                case,
                self._registry,
            )

        except Exception as error:

            return AgentCaseResult(
                status="planning_error",
                reason=(
                    "Planning failed: "
                    f"{type(error).__name__}"
                ),
                latency_ms=self._elapsed_ms(started),
                **common,
            )

        metadata = {
            "provider": planning.metadata.provider,
            "model": planning.metadata.model,
            "total_tokens": planning.metadata.total_tokens,
            "planning_latency_ms": (
                planning.metadata.latency_ms
            ),
        }

        if (
            planning.status != "ready"
            or planning.plan is None
        ):

            return AgentCaseResult(
                status="planning_incomplete",
                reason="No executable plan was generated.",
                latency_ms=self._elapsed_ms(started),
                **common,
                **metadata,
            )

        assessment = score_plan(
            case,
            planning.plan,
        )

        if not assessment.correct:

            return AgentCaseResult(
                status="incorrect_plan",
                reason="Plan failed benchmark requirements.",
                plan_assessment=assessment,
                latency_ms=self._elapsed_ms(started),
                **common,
                **metadata,
            )

        try:

            workflow = await self._execute(
                planning.plan,
                mode,
            )

            report = self._report_builder.build(
                workflow
            )

        except Exception as error:

            return AgentCaseResult(
                status="execution_error",
                reason=(
                    "Workflow execution failed: "
                    f"{type(error).__name__}"
                ),
                plan_assessment=assessment,
                latency_ms=self._elapsed_ms(started),
                **common,
                **metadata,
            )

        expected_steps = len(
            planning.plan.steps
        )

        executed_tools = tuple(
            result.tool_name
            for result in workflow.results
        )

        execution_success = (
            workflow.status == "success"
            and workflow.planned_steps == expected_steps
            and workflow.executed_steps == expected_steps
            and workflow.successful_steps == expected_steps
            and executed_tools == assessment.selected_tools
            and all(
                result.status == "success"
                for result in workflow.results
            )
        )

        tool_results_correct = (
            execution_success
            and all(
                self.verify_tool_result(result)
                for result in workflow.results
            )
        )

        evidence_valid = report_evidence_is_valid(
            workflow,
            report,
        )

        report_complete = (
            report.status == "complete"
        )

        workflow_assessment = WorkflowAssessment(
            execution_success=execution_success,
            tool_results_correct=tool_results_correct,
            evidence_valid=evidence_valid,
            report_complete=report_complete,
            planned_steps=workflow.planned_steps,
            executed_steps=workflow.executed_steps,
            successful_steps=workflow.successful_steps,
            workflow_latency_ms=workflow.latency_ms,
        )

        correct = all([
            execution_success,
            tool_results_correct,
            evidence_valid,
            report_complete,
        ])

        return AgentCaseResult(
            status=(
                "passed"
                if correct
                else "failed"
            ),
            reason=(
                "Plan, execution and evidence passed."
                if correct
                else "Workflow or evidence checks failed."
            ),
            plan_assessment=assessment,
            workflow_assessment=workflow_assessment,
            latency_ms=self._elapsed_ms(started),
            **common,
            **metadata,
        )
