from contextlib import nullcontext
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from backend.app.schemas.agent_tools import (
    EmptyToolArguments,
    ToolOutcome,
)

from backend.app.schemas.knowledge import (
    KnowledgeContext,
    KnowledgeSource,
)

from backend.app.services.agent.business_tools import (
    BusinessTools,
)

from backend.app.services.agent.tool_registry import (
    ToolRegistry,
    ToolSpec,
)

from backend.app.services.rag.runtime import (
    KnowledgeRuntimeError,
)


@pytest.fixture
def dataframe():

    return pd.DataFrame(
        {
            "region": [
                "Lagos",
                "Abuja",
                "Kano",
            ],
            "revenue": [
                14110,
                6430,
                5300,
            ],
        }
    )


@pytest.fixture
def registry(dataframe):

    return BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
    ).build_registry()


def test_registered_tools(registry):

    names = {
        tool.name
        for tool in registry.list_tools()
    }

    assert names == {
        "inspect_dataset_schema",
        "retrieve_business_knowledge",
        "analyze_dataset",
    }


def test_tool_input_schema(registry):

    definitions = {
        tool.name: tool
        for tool in registry.list_tools()
    }

    schema = definitions[
        "analyze_dataset"
    ].input_schema

    assert "question" in schema["properties"]

    assert schema["additionalProperties"] is False


def test_unknown_tool(registry):

    result = registry.execute(
        "unknown_tool",
        {},
    )

    assert result.status == "error"

    assert result.error_code == "unknown_tool"


def test_invalid_tool_arguments(registry):

    result = registry.execute(
        "analyze_dataset",
        {"question": ""},
    )

    assert result.status == "error"

    assert result.error_code == "invalid_arguments"


def test_non_object_arguments(registry):

    result = registry.execute(
        "inspect_dataset_schema",
        [],
    )

    assert result.error_code == "invalid_arguments"


def test_dataset_override_rejected(registry):

    result = registry.execute(
        "inspect_dataset_schema",
        {"dataset_id": "other-dataset"},
    )

    assert result.error_code == "invalid_arguments"


def test_external_ai_disabled(dataframe):

    factory = Mock()

    registry = BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
        provider_factory=factory,
    ).build_registry()

    result = registry.execute(
        "analyze_dataset",
        {
            "question": (
                "What is the total revenue?"
            ),
        },
    )

    assert result.error_code == "external_ai_disabled"

    factory.assert_not_called()


def test_knowledge_disabled(registry):

    result = registry.execute(
        "retrieve_business_knowledge",
        {
            "question": (
                "What is the performance policy?"
            ),
        },
    )

    assert result.error_code == "knowledge_disabled"


def test_knowledge_analysis_permission(dataframe):

    factory = Mock()

    registry = BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_external_ai=True,
        allow_knowledge=False,
        provider_factory=factory,
    ).build_registry()

    result = registry.execute(
        "analyze_dataset",
        {
            "question": (
                "What is the total revenue?"
            ),
            "use_knowledge": True,
        },
    )

    assert result.error_code == "knowledge_disabled"

    factory.assert_not_called()


def test_inspect_dataset_schema(registry):

    result = registry.execute(
        "inspect_dataset_schema",
        {},
    )

    assert result.status == "success"

    assert result.data["dataset_id"] == "test-dataset"

    assert result.data["row_count"] == 3

    assert result.latency_ms >= 0

    columns = result.data[
        "schema"
    ]["tables"][0]["columns"]

    assert len(columns) == 2

    assert "revenue" in str(columns)


def test_knowledge_retrieval(dataframe):

    registry = BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_knowledge=True,
    ).build_registry()

    context = KnowledgeContext(
        status="available",
        sources=(
            KnowledgeSource(
                source_id="S1",
                document_id="document-1",
                chunk_id="chunk-1",
                filename="performance_policy.md",
                page_number=1,
                chunk_index=0,
                score=0.85,
                excerpt=(
                    "Regional revenue below 5000 "
                    "is classified as underperforming."
                ),
            ),
        ),
        latency_ms=10.0,
    )

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=context,
    ):

        result = registry.execute(
            "retrieve_business_knowledge",
            {
                "question": (
                    "What is an underperforming region?"
                ),
            },
        )

    assert result.status == "success"

    assert len(result.data["sources"]) == 1

    assert (
        result.data["sources"][0]["source_id"]
        == "S1"
    )


def test_no_matching_knowledge(dataframe):

    registry = BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_knowledge=True,
    ).build_registry()

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        return_value=KnowledgeContext(
            status="no_matches",
            latency_ms=1.0,
        ),
    ):

        result = registry.execute(
            "retrieve_business_knowledge",
            {
                "question": (
                    "What is the performance policy?"
                ),
            },
        )

    assert result.status == "clarification_required"

    assert result.data["sources"] == []


def test_knowledge_unavailable(dataframe):

    registry = BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_knowledge=True,
    ).build_registry()

    with patch(
        "backend.app.services.rag.runtime.retrieve_knowledge",
        side_effect=KnowledgeRuntimeError(
            "Temporary failure"
        ),
    ):

        result = registry.execute(
            "retrieve_business_knowledge",
            {
                "question": (
                    "What is the performance policy?"
                ),
            },
        )

    assert result.status == "error"

    assert (
        result.error_code
        == "knowledge_unavailable"
    )


def test_analysis_tool_delegation(dataframe):

    provider = Mock()

    factory = Mock(
        return_value=nullcontext(provider)
    )

    registry = BusinessTools(
        dataset_id="test-dataset",
        dataframe=dataframe,
        allow_external_ai=True,
        provider_factory=factory,
    ).build_registry()

    response = Mock(
        status="success",
        message="Analysis completed.",
    )

    response.model_dump.return_value = {
        "status": "success",
        "sql": (
            "SELECT SUM(revenue) FROM sales"
        ),
    }

    with patch(
        "backend.app.services.agent.business_tools.AnalysisService"
    ) as service:

        service.return_value.analyze.return_value = (
            response
        )

        result = registry.execute(
            "analyze_dataset",
            {
                "question": (
                    "What is the total revenue?"
                ),
            },
        )

        service.assert_called_once_with(
            provider
        )

        call = (
            service.return_value.analyze.call_args
        )

        assert (
            call.kwargs["dataset_id"]
            == "test-dataset"
        )

    assert result.status == "success"

    assert result.data["sql"] is not None


def test_duplicate_tool_registration():

    tool = ToolSpec(
        name="example",
        description="Example tool",
        arguments=EmptyToolArguments,
        handler=lambda arguments: ToolOutcome(
            status="success",
            message="Completed",
        ),
    )

    with pytest.raises(ValueError):

        ToolRegistry(
            tools=(tool, tool)
        )


def test_execution_error_is_sanitized():

    handler = Mock(
        side_effect=RuntimeError(
            "Sensitive internal configuration"
        )
    )

    registry = ToolRegistry(
        tools=(
            ToolSpec(
                name="example",
                description="Example tool",
                arguments=EmptyToolArguments,
                handler=handler,
            ),
        ),
    )

    result = registry.execute(
        "example",
        {},
    )

    assert result.status == "error"

    assert result.error_code == "execution_failed"

    assert "Sensitive" not in result.message
