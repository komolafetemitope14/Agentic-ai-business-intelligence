import json

from unittest.mock import Mock

import pytest

from pydantic import ValidationError

from backend.evaluation.observability import (
    build_trace_records,
    publish_records,
)


@pytest.fixture
def sql_report():

    return {
        "benchmark_version": "1.0.0",

        "mode": "live",

        "results": [
            {
                "case_id": "sql-001",

                "status": "passed",

                "latency_ms": 1000.0,

                "generated": True,

                "executed": True,

                "total_tokens": 150,

                "generation_latency_ms": 950.0,

                "execution_latency_ms": 5.0,

                "question": "private-business-question",

                "sql": "private-generated-sql",

                "rows": ["private-query-results"],

                "api_key": "private-api-key",
            }
        ],
    }


def test_sql_metadata_whitelist(sql_report):

    records = build_trace_records(
        sql_report,
        "sql",
    )

    assert len(records) == 1

    record = records[0]

    payload = json.dumps({
        "inputs": record.trace_inputs(),
        "outputs": record.trace_outputs(),
    })

    assert "private-business-question" not in payload

    assert "private-generated-sql" not in payload

    assert "private-query-results" not in payload

    assert "private-api-key" not in payload

    assert record.metrics.total_tokens == 150

    assert record.metrics.passed is True


def test_rag_metadata_excludes_documents():

    report = {
        "benchmark_version": "1.0.0",
        "mode": "local_retrieval",

        "results": [
            {
                "case_id": "rag-001",
                "status": "passed",
                "latency_ms": 10.0,
                "hit_at_one": 1.0,
                "recall_at_k": 1.0,
                "retrieved_filenames": [
                    "private-document.txt"
                ],
                "excerpt": "private-document-content",
            }
        ],
    }

    record = build_trace_records(
        report,
        "rag",
    )[0]

    payload = json.dumps(
        record.trace_outputs()
    )

    assert "private-document.txt" not in payload

    assert "private-document-content" not in payload

    assert record.metrics.recall_at_k == 1.0


def test_agent_metadata_conversion():

    report = {
        "benchmark_version": "1.0.0",
        "mode": "reference_replay",

        "results": [
            {
                "case_id": "agent-001",
                "status": "passed",
                "execution_mode": "local",
                "latency_ms": 100.0,

                "plan_assessment": {
                    "correct": True,
                    "required_tool_recall": 1.0,
                    "objective": "private-objective",
                },

                "workflow_assessment": {
                    "execution_success": True,
                    "tool_results_correct": True,
                    "evidence_valid": True,
                    "report_complete": True,
                    "workflow_latency_ms": 90.0,
                    "report": "private-management-report",
                },
            }
        ],
    }

    record = build_trace_records(
        report,
        "agent",
    )[0]

    assert record.metrics.plan_correct is True

    assert record.metrics.evidence_valid is True

    assert record.metrics.workflow_latency_ms == 90.0

    payload = json.dumps(
        record.trace_outputs()
    )

    assert "private-objective" not in payload

    assert "private-management-report" not in payload


def test_unknown_case_identifier_rejected(sql_report):

    sql_report["results"][0]["case_id"] = (
        "private-customer-id"
    )

    with pytest.raises(ValueError):

        build_trace_records(
            sql_report,
            "sql",
        )


def test_unknown_status_rejected(sql_report):

    sql_report["results"][0]["status"] = (
        "arbitrary-private-text"
    )

    with pytest.raises(ValidationError):

        build_trace_records(
            sql_report,
            "sql",
        )


def test_non_finite_metric_rejected(sql_report):

    sql_report["results"][0]["latency_ms"] = (
        float("nan")
    )

    with pytest.raises(ValidationError):

        build_trace_records(
            sql_report,
            "sql",
        )


def test_export_requires_consent(sql_report):

    records = build_trace_records(
        sql_report,
        "sql",
    )

    client = Mock()

    with pytest.raises(PermissionError):

        publish_records(
            records,
            client,
            "test-project",
        )

    client.create_run.assert_not_called()


def test_authorized_metadata_export(sql_report):

    records = build_trace_records(
        sql_report,
        "sql",
    )

    client = Mock()

    run_ids = publish_records(
        records,
        client,
        "test-project",
        consent=True,
    )

    assert len(run_ids) == 1

    client.create_run.assert_called_once()

    kwargs = client.create_run.call_args.kwargs

    assert kwargs["project_name"] == "test-project"

    assert kwargs["inputs"]["case_id"] == "sql-001"

    assert kwargs["outputs"]["total_tokens"] == 150

    assert kwargs["outputs"]["passed"] is True

    assert "question" not in kwargs["inputs"]

    assert "sql" not in kwargs["outputs"]

    assert "api_key" not in kwargs["outputs"]
