import argparse
import hashlib
import json

from dataclasses import asdict

from datetime import datetime, timezone

from pathlib import Path

from statistics import mean

import pandas as pd

from backend.app.core.config import PROJECT_ROOT

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)

from backend.app.services.schema_security import (
    SchemaSecurityService,
)

from backend.app.services.schema_context import (
    SchemaContextService,
)

from backend.app.services.secure_database import (
    SecureDatabaseService,
)

from backend.evaluation.benchmark import (
    load_benchmark,
)

from backend.evaluation.sql_evaluator import (
    SQLCandidate,
    SQLCaseResult,
    SQLEvaluator,
    reference_candidate,
)


def prepare_schema(
    dataframe: pd.DataFrame,
) -> DatabaseSchema:

    with SecureDatabaseService(
        dataframe
    ) as database:

        columns = database.get_table_schema(
            "sales"
        )

    schema = DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=tuple(
                    ColumnSchema.model_validate(column)
                    for column in columns
                ),
            ),
        ),
    )

    SchemaSecurityService().validate_schema(
        schema
    )

    SchemaContextService().build_context(
        schema
    )

    return schema


def run_cases(
    evaluator,
    cases,
    results,
):

    for index, case in enumerate(
        cases,
        start=1,
    ):

        print(
            f"\n[{index}/{len(cases)}] {case.case_id}",
            flush=True,
        )

        print(
            "Question:",
            case.question,
            flush=True,
        )

        result = evaluator.evaluate(
            case
        )

        results.append(result)

        print(
            "Status:",
            result.status,
            flush=True,
        )

        print("Reason:", result.reason)

        print(
            f"Latency: {result.latency_ms:.3f} ms"
        )

        print(
            "Tokens:",
            result.total_tokens,
            flush=True,
        )


def build_report(
    benchmark,
    mode,
    requested_cases,
    results,
    run_status,
    include_examples,
):

    total = len(results)

    passed = sum(
        result.status == "passed"
        for result in results
    )

    generated = sum(
        result.generated
        for result in results
    )

    executed = sum(
        result.executed
        for result in results
    )

    token_measurements = [
        result.total_tokens
        for result in results
        if result.total_tokens is not None
    ]

    execution_latencies = [
        result.execution_latency_ms
        for result in results
        if result.execution_latency_ms is not None
    ]

    return {
        "benchmark_version": benchmark.version,

        "dataset_sha256": hashlib.sha256(
            benchmark.dataset_path.read_bytes()
        ).hexdigest(),

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "mode": mode,

        "run_status": run_status,

        "include_examples": include_examples,

        "requested_cases": requested_cases,

        "total_cases": total,

        "passed_cases": passed,

        "generated_cases": generated,

        "executed_cases": executed,

        "execution_accuracy": (
            passed / total
            if total
            else None
        ),

        "generation_success_rate": (
            generated / total
            if total
            else None
        ),

        "execution_success_rate": (
            executed / total
            if total
            else None
        ),

        "mean_latency_ms": (
            round(
                mean(
                    result.latency_ms
                    for result in results
                ),
                3,
            )
            if total
            else None
        ),

        "mean_execution_latency_ms": (
            round(
                mean(execution_latencies),
                3,
            )
            if execution_latencies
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

        "results": [
            asdict(result)
            for result in results
        ],
    }


def save_report(
    report: dict,
    mode: str,
) -> Path:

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
        / f"sql-{mode}-{timestamp}.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    return report_path


def main() -> int:

    parser = argparse.ArgumentParser(
        description="Evaluate Text-to-SQL execution."
    )

    parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "Use the configured external AI provider. "
            "This may incur API costs."
        ),
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit the number of evaluation questions.",
    )

    parser.add_argument(
        "--include-examples",
        action="store_true",
        help="Enable few-shot prompting in live evaluation.",
    )

    args = parser.parse_args()

    benchmark = load_benchmark()

    cases = benchmark.sql_cases

    if args.limit is not None:

        if not 1 <= args.limit <= len(cases):

            parser.error(
                f"--limit must be between 1 and {len(cases)}."
            )

        cases = cases[:args.limit]

    if args.include_examples and not args.live:

        parser.error(
            "--include-examples requires --live."
        )

    dataframe = pd.read_csv(
        benchmark.dataset_path
    )

    mode = (
        "live"
        if args.live
        else "reference_replay"
    )

    results: list[SQLCaseResult] = []

    run_status = "complete"

    print("=== TEXT-TO-SQL EVALUATION ===")

    print("Benchmark:", benchmark.version)

    print("Mode:", mode)

    print(
        "Questions:",
        len(cases),
        flush=True,
    )

    try:

        if args.live:

            from backend.app.services.llm.factory import (
                create_llm_provider,
            )

            from backend.app.services.sql_generation import (
                SQLGenerationService,
            )

            schema = prepare_schema(
                dataframe
            )

            with create_llm_provider() as provider:

                generation_service = (
                    SQLGenerationService(
                        provider
                    )
                )

                def generate_candidate(case):

                    generation = (
                        generation_service.generate_with_metadata(
                            question=case.question,
                            schema=schema,
                            include_examples=(
                                args.include_examples
                            ),
                        )
                    )

                    response = generation.response

                    metadata = generation.metadata

                    return SQLCandidate(
                        sql=response.sql,
                        status=response.status,
                        provider=metadata.provider,
                        model=metadata.model,
                        total_tokens=metadata.total_tokens,
                        generation_latency_ms=(
                            metadata.generation_latency_ms
                        ),
                    )

                evaluator = SQLEvaluator(
                    dataframe=dataframe,
                    candidate_generator=generate_candidate,
                )

                run_cases(
                    evaluator,
                    cases,
                    results,
                )

        else:

            evaluator = SQLEvaluator(
                dataframe=dataframe,
                candidate_generator=reference_candidate,
            )

            run_cases(
                evaluator,
                cases,
                results,
            )

    except KeyboardInterrupt:

        run_status = "interrupted"

        print(
            "\nEvaluation interrupted. "
            "Preserving completed results.",
            flush=True,
        )

    except Exception as error:

        run_status = "failed"

        print(
            "\nEvaluation runner failed:",
            type(error).__name__,
            flush=True,
        )

    report = build_report(
        benchmark=benchmark,
        mode=mode,
        requested_cases=len(cases),
        results=results,
        run_status=run_status,
        include_examples=args.include_examples,
    )

    report_path = save_report(
        report,
        mode,
    )

    print("\n=== EVALUATION SUMMARY ===")

    print("Run status:", run_status)

    print(
        "Requested questions:",
        report["requested_cases"],
    )

    print(
        "Completed questions:",
        report["total_cases"],
    )

    print(
        "Correct results:",
        report["passed_cases"],
    )

    accuracy = report["execution_accuracy"]

    print(
        "Execution accuracy:",
        (
            f"{accuracy:.2%}"
            if accuracy is not None
            else "Unavailable"
        ),
    )

    print(
        "Mean latency:",
        report["mean_latency_ms"],
        "ms",
    )

    print(
        "Known total tokens:",
        report["known_total_tokens"],
    )

    print("Report:", report_path)

    if not args.live:

        print(
            "\nReference replay measures the "
            "evaluation and execution pipeline, "
            "not LLM accuracy."
        )

    if run_status == "interrupted":

        return 130

    if run_status != "complete":

        return 1

    return (
        0
        if report["passed_cases"] == len(cases)
        else 1
    )


if __name__ == "__main__":

    raise SystemExit(main())
