import json

from unittest.mock import Mock, patch

import pandas as pd
import pytest

from backend.app.schemas.analysis import (
    AnalysisRequest,
)

from backend.app.schemas.knowledge import (
    KnowledgeContext,
    KnowledgeSource,
)

from backend.app.services.analysis import (
    AnalysisService,
    PromptMeasuringProvider,
)

from backend.app.services.rag.runtime import (
    KnowledgeRuntimeError,
)


QUESTION = (
    "Which regions are underperforming "
    "according to our business performance policy?"
)

SQL = (
    "SELECT region, SUM(revenue) AS total_revenue "
    "FROM sales "
    "GROUP BY region "
    "HAVING SUM(revenue) < 5000 "
    "ORDER BY total_revenue ASC"
)


@pytest.fixture
def dataframe():

    return pd.DataFrame(
        {
            "region": [
                "Lagos",
                "Ibadan",
                "Port Harcourt",
            ],
            "revenue": [
                14110,
                4280,
                3700,
            ],
        }
    )


@pytest.fixture
def provider():

    provider = Mock()

    provider.provider_name = "gemini"

    provider.model_name = "test-model"

    return provider


@pytest.fixture
def knowledge():

    source = KnowledgeSource(
        source_id="S1",
        document_id="document-1",
        chunk_id="chunk-1",
        filename="performance_policy.md",
        page_number=1,
        chunk_index=0,
        score=0.85,
        excerpt=(
            "Regions with total revenue below "
            "5000 are classified as underperforming."
        ),
    )

    return KnowledgeContext(
        status="available",
        sources=(source,),
        latency_ms=10.0,
    )


def llm_response(payload):

    return Mock(
        content=json.dumps(payload),
        provider="gemini",
        model="test-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )


def configure_provider(provider, citation):

    provider.generate.side_effect = [
        llm_response(
            {
                "status": "success",
                "sql": SQL,
                "explanation": (
                    "Identify underperforming regions."
                ),
            }
        ),
        llm_response(
            {
                "summary": (
                    "Two regions are underperforming "
                    f"{citation}."
                ),
                "insights": [
                    "Port Harcourt generated 3700.",
                    "Ibadan generated 4280.",
                ],
                "limitations": [],
            }
        ),
    ]


def test_no_matching_knowledge(
    dataframe,
    provider,
):

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=KnowledgeContext(
            status="no_matches",
            latency_ms=1.0,
        ),
    ):

        result = AnalysisService(provider).analyze(
            dataset_id="test-dataset",
            request=AnalysisRequest(
                question=QUESTION,
                use_knowledge=True,
            ),
            dataframe=dataframe,
        )

    assert result.status == "clarification_required"
    assert result.knowledge.status == "no_matches"
    assert result.generation_metadata is None
    assert result.sql is None
    assert result.execution is None
    assert result.explanation is None

    provider.generate.assert_not_called()


def test_knowledge_service_unavailable(
    dataframe,
    provider,
):

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        side_effect=KnowledgeRuntimeError(
            "Service unavailable"
        ),
    ):

        result = AnalysisService(provider).analyze(
            dataset_id="test-dataset",
            request=AnalysisRequest(
                question=QUESTION,
                use_knowledge=True,
            ),
            dataframe=dataframe,
        )

    assert result.status == "clarification_required"
    assert result.knowledge.status == "unavailable"
    assert result.generation_metadata is None
    assert result.execution is None

    provider.generate.assert_not_called()


def test_available_context_without_sources(
    dataframe,
    provider,
):

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=KnowledgeContext(
            status="available",
            sources=(),
            latency_ms=1.0,
        ),
    ):

        result = AnalysisService(provider).analyze(
            dataset_id="test-dataset",
            request=AnalysisRequest(
                question=QUESTION,
                use_knowledge=True,
            ),
            dataframe=dataframe,
        )

    assert result.status == "clarification_required"
    assert result.knowledge.status == "no_matches"

    provider.generate.assert_not_called()


def test_knowledge_grounded_analysis(
    dataframe,
    provider,
    knowledge,
):

    configure_provider(provider, "[S1]")

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=knowledge,
    ):

        result = AnalysisService(provider).analyze(
            dataset_id="test-dataset",
            request=AnalysisRequest(
                question=QUESTION,
                use_knowledge=True,
            ),
            dataframe=dataframe,
        )

    assert result.status == "success"

    assert result.execution is not None

    assert result.execution.row_count == 2

    assert [
        tuple(row)
        for row in result.execution.rows
    ] == [
        ("Port Harcourt", 3700),
        ("Ibadan", 4280),
    ]

    assert result.knowledge.status == "available"

    assert result.knowledge.citation_status == "resolved"

    assert len(result.knowledge.citations) == 1

    assert (
        result.knowledge.citations[0].source_id
        == "S1"
    )

    assert provider.generate.call_count == 2


def test_invalid_citation_preserves_database_results(
    dataframe,
    provider,
    knowledge,
):

    configure_provider(provider, "[S99]")

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=knowledge,
    ):

        result = AnalysisService(provider).analyze(
            dataset_id="test-dataset",
            request=AnalysisRequest(
                question=QUESTION,
                use_knowledge=True,
            ),
            dataframe=dataframe,
        )

    assert result.status == "success"

    assert result.execution is not None

    assert result.execution.row_count == 2

    assert result.knowledge.citation_status == "invalid"

    assert result.knowledge.citations == ()

    assert result.explanation.status == "fallback"


def test_actual_enriched_prompt_size(
    dataframe,
    provider,
    knowledge,
):

    configure_provider(provider, "[S1]")

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=knowledge,
    ):

        result = AnalysisService(provider).analyze(
            dataset_id="test-dataset",
            request=AnalysisRequest(
                question=QUESTION,
                use_knowledge=True,
            ),
            dataframe=dataframe,
        )

    call = provider.generate.call_args_list[0]

    expected_characters = (
        len(call.kwargs["prompt"])
        + len(call.kwargs["system_prompt"])
    )

    assert result.generation_metadata is not None

    assert (
        result.generation_metadata.prompt_characters
        == expected_characters
    )

    assert (
        result.generation_metadata.prompt_version
        == "1.2.0"
    )


def test_measuring_provider_does_not_close_provider(
    provider,
):

    measuring_provider = PromptMeasuringProvider(
        provider
    )

    measuring_provider.close()

    provider.close.assert_not_called()
