import argparse
import asyncio
import hashlib
import json

from dataclasses import asdict

from datetime import datetime, timezone

from statistics import mean

import pandas as pd

from backend.app.core.config import PROJECT_ROOT

from backend.evaluation.benchmark import (
    load_benchmark,
)

from backend.evaluation.agent_evaluator import (
    AgentEvaluator,
    reference_plan,
)


def summarize_results(results):

    total = len(results)

    passed = sum(
        result.status == "passed"
        for result in results
    )

    correct_plans = sum(
        result.plan_assessment is not None
        and result.plan_assessment.correct
        for result in results
    )

    completed_workflows = sum(
        result.workflow_assessment is not None
        and result.workflow_assessment.execution_success
        for result in results
    )

    correct_tool_results = sum(
        result.workflow_assessment is not None
        and result.workflow_assessment.tool_results_correct
        for result in results
    )

    valid_evidence = sum(
        result.workflow_assessment is not None
        and result.workflow_assessment.evidence_valid
        for result in results
    )

    complete_reports = sum(
        result.workflow_assessment is not None
        and result.workflow_assessment.report_complete
        for result in results
    )

    token_measurements = [
        result.total_tokens
        for result in results
        if result.total_tokens is not None
    ]

    workflow_latencies = [
        result.workflow_assessment.workflow_latency_ms
        for result in results
        if result.workflow_assessment is not None
    ]

    return {
        "total_evaluations": total,

        "passed_evaluations": passed,

        "pass_rate": (
            passed / total if total else None
        ),

        "plan_correctness_rate": (
            correct_plans / total if total else None
        ),

        "workflow_success_rate": (
            completed_workflows / total if total else None
        ),

        "tool_result_accuracy": (
            correct_tool_results / total if total else None
        ),

        "evidence_validity_rate": (
            valid_evidence / total if total else None
        ),

        "report_completion_rate": (
            complete_reports / total if total else None
        ),

        "mean_required_tool_recall": (
            mean(
                result.plan_assessment.required_tool_recall
                if result.plan_assessment is not None
                else 0.0
                for result in results
            )
            if total
            else None
        ),

        "mean_latency_ms": (
            mean(
                result.latency_ms
                for result in results
            )
            if total
            else None
        ),

        "mean_workflow_latency_ms": (
            mean(workflow_latencies)
            if workflow_latencies
            else None
        ),

        "known_total_tokens": (
            sum(token_measurements)
            if token_measurements
            else None
        ),

        "token_measurement_count": len(
            token_measurements
        ),
    }


async def run_evaluations(
    evaluator,
    cases,
    modes,
    results,
):

    for mode in modes:

        for case in cases:

            print(
                f"\n[{mode}] {case.case_id}",
                flush=True,
            )

            print(
                "Objective:",
                case.objective,
                flush=True,
            )

            result = await evaluator.evaluate(
                case,
                mode,
            )

            results.append(result)

            print("Status:", result.status)

            if result.plan_assessment:

                print(
                    "Selected tools:",
                    result.plan_assessment.selected_tools,
                )

                print(
                    "Required tool recall:",
                    result.plan_assessment.required_tool_recall,
                )

            if result.workflow_assessment:

                print(
                    "Successful steps:",
                    result.workflow_assessment.successful_steps,
                )

                print(
                    "Tool results correct:",
                    result.workflow_assessment.tool_results_correct,
                )

                print(
                    "Evidence valid:",
                    result.workflow_assessment.evidence_valid,
                )

            print(
                "Latency:",
                f"{result.latency_ms:.3f} ms",
                flush=True,
            )


def main() -> int:

    parser = argparse.ArgumentParser(
        description="Evaluate business intelligence agents."
    )

    parser.add_argument(
        "--mode",
        choices=["local", "mcp", "both"],
        default="both",
    )

    parser.add_argument(
        "--live",
        action="store_true",
        help="Use an external AI provider for planning.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
    )

    args = parser.parse_args()

    if args.live and args.mode == "both":

        parser.error(
            "Live evaluation requires one execution mode."
        )

    benchmark = load_benchmark()

    cases = benchmark.agent_cases

    if args.limit is not None:

        if not 1 <= args.limit <= len(cases):

            parser.error(
                f"--limit must be between 1 and {len(cases)}."
            )

        cases = cases[:args.limit]

    modes = (
        ["local", "mcp"]
        if args.mode == "both"
        else [args.mode]
    )

    dataframe = pd.read_csv(
        benchmark.dataset_path
    )

    evaluation_mode = (
        "live"
        if args.live
        else "reference_replay"
    )

    results = []

    run_status = "complete"

    print("=== AGENT EVALUATION ===")

    print("Benchmark:", benchmark.version)

    print("Evaluation mode:", evaluation_mode)

    print("Execution modes:", modes)

    print("Objectives:", len(cases))

    print(
        "Requested evaluations:",
        len(cases) * len(modes),
        flush=True,
    )

    try:

        if args.live:

            from backend.app.services.llm.factory import (
                create_llm_provider,
            )

            from backend.app.services.agent.planner import (
                AgentPlanner,
            )

            with create_llm_provider() as provider:

                def generate_plan(case, registry):

                    planner = AgentPlanner(
                        provider=provider,
                        registry=registry,
                        allow_external_ai=True,
                        allow_knowledge=False,
                        allow_ai_analysis=False,
                    )

                    return planner.plan(
                        case.objective
                    )

                evaluator = AgentEvaluator(
                    benchmark=benchmark,
                    dataframe=dataframe,
                    plan_generator=generate_plan,
                )

                asyncio.run(
                    run_evaluations(
                        evaluator,
                        cases,
                        modes,
                        results,
                    )
                )

        else:

            evaluator = AgentEvaluator(
                benchmark=benchmark,
                dataframe=dataframe,
                plan_generator=reference_plan,
            )

            asyncio.run(
                run_evaluations(
                    evaluator,
                    cases,
                    modes,
                    results,
                )
            )

    except KeyboardInterrupt:

        run_status = "interrupted"

        print(
            "\nEvaluation interrupted. "
            "Preserving completed results."
        )

    except Exception as error:

        run_status = "failed"

        print(
            "Evaluation runner failed:",
            type(error).__name__,
        )

    summary = summarize_results(
        results
    )

    summaries_by_mode = {
        mode: summarize_results([
            result
            for result in results
            if result.execution_mode == mode
        ])
        for mode in modes
    }

    report = {
        "benchmark_version": benchmark.version,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset_sha256": hashlib.sha256(
            benchmark.dataset_path.read_bytes()
        ).hexdigest(),

        "mode": evaluation_mode,

        "run_status": run_status,

        "requested_evaluations": (
            len(cases) * len(modes)
        ),

        "summary": summary,

        "summaries_by_mode": summaries_by_mode,

        "results": [
            asdict(result)
            for result in results
        ],
    }

    output_directory = (
        PROJECT_ROOT
        / "data"
        / "processed"
        / "evaluation"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%S%fZ")

    report_path = (
        output_directory
        / f"agent-{evaluation_mode}-{timestamp}.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("\n=== AGENT EVALUATION SUMMARY ===")

    print("Run status:", run_status)

    for name, value in summary.items():

        print(f"{name}: {value}")

    print("\nReport:", report_path)

    if not args.live:

        print(
            "\nReference replay measures workflow and "
            "evidence reliability, not LLM planning accuracy."
        )

    if run_status == "interrupted":

        return 130

    if run_status != "complete":

        return 1

    return (
        0
        if summary["passed_evaluations"]
        == len(cases) * len(modes)
        else 1
    )


if __name__ == "__main__":

    raise SystemExit(main())
