from datetime import datetime, timezone

from typing import Literal

from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from backend.evaluation.benchmark import (
    load_benchmark,
)


EvaluationKind = Literal[
    "sql",
    "rag",
    "agent",
]


EvaluationOutcome = Literal[
    "passed",
    "failed",
    "error",
    "incorrect",
    "generation_incomplete",
    "generation_error",
    "execution_error",
    "planning_error",
    "planning_incomplete",
    "incorrect_plan",
]


class TraceMetrics(BaseModel):
    """Explicitly permitted evaluation telemetry."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    status: EvaluationOutcome

    passed: bool

    latency_ms: float = Field(ge=0)

    total_tokens: int | None = Field(
        default=None,
        ge=0,
    )

    generation_latency_ms: float | None = Field(
        default=None,
        ge=0,
    )

    execution_latency_ms: float | None = Field(
        default=None,
        ge=0,
    )

    planning_latency_ms: float | None = Field(
        default=None,
        ge=0,
    )

    workflow_latency_ms: float | None = Field(
        default=None,
        ge=0,
    )

    generated: bool | None = None

    executed: bool | None = None

    hit_at_one: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    hit_at_three: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    recall_at_k: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    reciprocal_rank: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    abstention_correct: bool | None = None

    plan_correct: bool | None = None

    required_tool_recall: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    workflow_success: bool | None = None

    tool_results_correct: bool | None = None

    evidence_valid: bool | None = None

    report_complete: bool | None = None


class TraceRecord(BaseModel):
    """Privacy-limited benchmark evaluation record."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    benchmark_version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$",
    )

    case_id: str = Field(
        pattern=r"^(sql|rag|agent)-[0-9]{3}$",
    )

    evaluation_kind: EvaluationKind

    evaluation_mode: Literal[
        "reference_replay",
        "live",
        "local_retrieval",
    ]

    execution_mode: Literal[
        "local",
        "mcp",
    ] | None = None

    metrics: TraceMetrics

    def trace_inputs(self) -> dict:

        return {
            "benchmark_version": self.benchmark_version,
            "case_id": self.case_id,
            "evaluation_kind": self.evaluation_kind,
            "evaluation_mode": self.evaluation_mode,
            "execution_mode": self.execution_mode,
        }

    def trace_outputs(self) -> dict:

        return self.metrics.model_dump(
            mode="json",
            exclude_none=True,
        )


def build_trace_records(
    report: dict,
    kind: EvaluationKind,
) -> list[TraceRecord]:
    """Convert benchmark reports into whitelisted metadata."""

    benchmark = load_benchmark()

    if report.get("benchmark_version") != benchmark.version:

        raise ValueError(
            "Unsupported benchmark version."
        )

    case_groups = {
        "sql": benchmark.sql_cases,
        "rag": benchmark.retrieval_cases,
        "agent": benchmark.agent_cases,
    }

    if kind not in case_groups:

        raise ValueError(
            "Unsupported evaluation type."
        )

    accepted_modes = (
        {"local_retrieval"}
        if kind == "rag"
        else {"reference_replay", "live"}
    )

    mode = report.get("mode")

    if mode not in accepted_modes:

        raise ValueError(
            "Invalid evaluation mode."
        )

    allowed_ids = {
        case.case_id
        for case in case_groups[kind]
    }

    results = report.get("results")

    if not isinstance(results, list):

        raise ValueError(
            "Evaluation results must be a list."
        )

    records = []

    for result in results:

        if not isinstance(result, dict):

            raise ValueError(
                "Evaluation result must be an object."
            )

        case_id = result.get("case_id")

        if (
            not isinstance(case_id, str)
            or case_id not in allowed_ids
        ):

            raise ValueError(
                "Unknown benchmark case identifier."
            )

        status = result.get("status")

        metrics = {
            "status": status,
            "passed": status == "passed",
            "latency_ms": result.get("latency_ms"),
        }

        if kind == "sql":

            metrics.update({
                "total_tokens": result.get(
                    "total_tokens"
                ),
                "generation_latency_ms": result.get(
                    "generation_latency_ms"
                ),
                "execution_latency_ms": result.get(
                    "execution_latency_ms"
                ),
                "generated": result.get(
                    "generated"
                ),
                "executed": result.get(
                    "executed"
                ),
            })

        elif kind == "rag":

            metrics.update({
                "hit_at_one": result.get(
                    "hit_at_one"
                ),
                "hit_at_three": result.get(
                    "hit_at_three"
                ),
                "recall_at_k": result.get(
                    "recall_at_k"
                ),
                "reciprocal_rank": result.get(
                    "reciprocal_rank"
                ),
                "abstention_correct": result.get(
                    "abstention_correct"
                ),
            })

        else:

            planning = (
                result.get("plan_assessment") or {}
            )

            workflow = (
                result.get("workflow_assessment") or {}
            )

            metrics.update({
                "total_tokens": result.get(
                    "total_tokens"
                ),
                "planning_latency_ms": result.get(
                    "planning_latency_ms"
                ),
                "workflow_latency_ms": workflow.get(
                    "workflow_latency_ms"
                ),
                "plan_correct": planning.get(
                    "correct"
                ),
                "required_tool_recall": planning.get(
                    "required_tool_recall"
                ),
                "workflow_success": workflow.get(
                    "execution_success"
                ),
                "tool_results_correct": workflow.get(
                    "tool_results_correct"
                ),
                "evidence_valid": workflow.get(
                    "evidence_valid"
                ),
                "report_complete": workflow.get(
                    "report_complete"
                ),
            })

        record = TraceRecord(
            benchmark_version=benchmark.version,
            case_id=case_id,
            evaluation_kind=kind,
            evaluation_mode=mode,
            execution_mode=(
                result.get("execution_mode")
                if kind == "agent"
                else None
            ),
            metrics=TraceMetrics.model_validate(
                metrics
            ),
        )

        records.append(record)

    return records


def publish_records(
    records: list[TraceRecord],
    client,
    project_name: str,
    *,
    consent: bool = False,
) -> list[str]:
    """Publish only validated metadata after explicit consent."""

    if consent is not True:

        raise PermissionError(
            "External observability export is not authorized."
        )

    if not project_name.strip():

        raise ValueError(
            "LangSmith project name is required."
        )

    published = []

    for record in records:

        run_id = uuid4()

        imported_at = datetime.now(
            timezone.utc
        )

        client.create_run(
            id=run_id,

            name=(
                f"bi-{record.evaluation_kind}"
                "-evaluation-import"
            ),

            run_type="chain",

            project_name=project_name,

            inputs=record.trace_inputs(),

            outputs=record.trace_outputs(),

            tags=[
                "synthetic-benchmark",
                "metadata-only",
                "evaluation-import",
            ],

            start_time=imported_at,

            end_time=imported_at,
        )

        published.append(
            str(run_id)
        )

    return published
