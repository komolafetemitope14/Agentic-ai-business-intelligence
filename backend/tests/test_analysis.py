import json

from unittest.mock import Mock

import pandas as pd
import pytest

from backend.app.schemas.analysis import (
    AnalysisRequest,
)
from backend.app.schemas.sql_execution import (
    SQLExecutionErrorCode,
)
from backend.app.services.analysis import (
    AnalysisPreparationError,
    AnalysisService,
)
from backend.app.services.llm.base import (
    LLMProvider,
    LLMResponse,
    LLMRateLimitError,
    LLMTimeoutError,
)
from backend.app.services.sql_execution import (
    SQLExecutionError,
)
from backend.app.services.sql_generation_errors import (
    SQLGenerationError,
    SQLGenerationErrorCode,
)


DATASET_ID = "test-dataset"

QUESTION = "What is the total revenue?"

SQL = "SELECT SUM(revenue) AS total FROM sales"


def llm_response(payload):

    return LLMResponse(
        content=json.dumps(payload),
        provider="gemini",
        model="test-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
    )


def generated_sql(sql=SQL):

    return llm_response(
        {
            "status": "success",
            "sql": sql,
            "explanation": (
                "Calculate the requested metric."
            ),
        }
    )


def generated_explanation():

    return llm_response(
        {
            "summary": "Total revenue is 2150.",
            "insights": [],
            "limitations": [],
        }
    )


@pytest.fixture
def dataframe():

    return pd.DataFrame(
        {
            "product": [
                "Laptop",
                "Monitor",
                "Tablet",
            ],
            "revenue": [1200, 350, 600],
            "region": [
                "Lagos",
                "Abuja",
                "Lagos",
            ],
        }
    )


@pytest.fixture
def provider():

    mock = Mock(spec=LLMProvider)

    mock.generate.side_effect = [
        generated_sql(),
        generated_explanation(),
    ]

    return mock


@pytest.fixture
def service(provider):

    return AnalysisService(provider)


@pytest.fixture
def request_data():

    return AnalysisRequest(
        question=QUESTION
    )


def test_complete_analysis(
    service,
    request_data,
    dataframe,
    provider,
):

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    assert result.status == "success"
    assert result.dataset_id == DATASET_ID
    assert result.sql == SQL
    assert result.execution.rows == ((2150,),)
    assert result.explanation.status == "success"
    assert result.total_latency_ms >= 0

    assert provider.generate.call_count == 2


def test_generation_metadata(
    service,
    request_data,
    dataframe,
):

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    metadata = result.generation_metadata

    assert metadata.provider == "gemini"
    assert metadata.total_tokens == 150
    assert metadata.prompt_strategy == "zero_shot"


def test_few_shot_strategy(
    service,
    dataframe,
):

    request_data = AnalysisRequest(
        question=QUESTION,
        include_examples=True,
    )

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    assert (
        result.generation_metadata.prompt_strategy
        == "few_shot"
    )


@pytest.mark.parametrize(
    "status",
    [
        "unsupported",
        "clarification_required",
    ],
)
def test_incomplete_analysis(
    service,
    provider,
    dataframe,
    request_data,
    status,
):

    provider.generate.side_effect = [
        llm_response(
            {
                "status": status,
                "sql": None,
                "explanation": (
                    "More information is required."
                ),
            }
        )
    ]

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    assert result.status == status
    assert result.sql is None
    assert result.execution is None
    assert result.explanation is None

    assert provider.generate.call_count == 1


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM sales",
        "DROP TABLE sales",
        "SELECT salary FROM sales",
        "SELECT revenue FROM employees",
        "SELECT * FROM sales",
    ],
)
def test_unsafe_sql_rejected(
    service,
    provider,
    dataframe,
    request_data,
    sql,
):

    provider.generate.side_effect = [
        generated_sql(sql)
    ]

    with pytest.raises(SQLExecutionError) as error:

        service.analyze(
            DATASET_ID,
            request_data,
            dataframe,
        )

    assert error.value.code == (
        SQLExecutionErrorCode.VALIDATION_REJECTED
    )

    assert provider.generate.call_count == 1


def test_explanation_failure_preserves_results(
    service,
    provider,
    dataframe,
    request_data,
):

    provider.generate.side_effect = [
        generated_sql(),
        LLMTimeoutError("Provider timeout"),
    ]

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    assert result.status == "success"

    assert result.execution.rows == ((2150,),)

    assert result.explanation.status == "fallback"


def test_empty_results_skip_explanation(
    service,
    provider,
    dataframe,
    request_data,
):

    provider.generate.side_effect = [
        generated_sql(
            "SELECT revenue FROM sales "
            "WHERE revenue < 0"
        )
    ]

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    assert result.execution.row_count == 0

    assert (
        result.explanation.status
        == "empty_results"
    )

    assert provider.generate.call_count == 1


def test_provider_rate_limit(
    service,
    provider,
    dataframe,
    request_data,
):

    provider.generate.side_effect = (
        LLMRateLimitError("Rate limit")
    )

    with pytest.raises(SQLGenerationError) as error:

        service.analyze(
            DATASET_ID,
            request_data,
            dataframe,
        )

    assert error.value.code == (
        SQLGenerationErrorCode.PROVIDER_RATE_LIMIT
    )


def test_invalid_dataset(
    service,
    provider,
    request_data,
):

    with pytest.raises(
        AnalysisPreparationError
    ):

        service.analyze(
            DATASET_ID,
            request_data,
            pd.DataFrame(),
        )

    provider.generate.assert_not_called()


def test_invalid_schema(
    service,
    provider,
    request_data,
):

    dataframe = pd.DataFrame(
        {
            "invalid;column": [123],
        }
    )

    with pytest.raises(
        AnalysisPreparationError
    ):

        service.analyze(
            DATASET_ID,
            request_data,
            dataframe,
        )

    provider.generate.assert_not_called()


def test_schema_sent_to_generation(
    service,
    provider,
    dataframe,
    request_data,
):

    service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    arguments = (
        provider.generate.call_args_list[0].kwargs
    )

    context = json.loads(
        arguments["prompt"]
    )

    serialized = json.dumps(context)

    assert "revenue" in serialized
    assert "product" in serialized

    assert "Laptop" not in serialized
    assert "1200" not in serialized


def test_actual_results_sent_to_explanation(
    service,
    provider,
    dataframe,
    request_data,
):

    service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    arguments = (
        provider.generate.call_args_list[1].kwargs
    )

    context = json.loads(
        arguments["prompt"]
    )

    assert context["rows"] == [[2150]]

    assert context["executed_sql"] == SQL


def test_response_serialization(
    service,
    dataframe,
    request_data,
):

    result = service.analyze(
        DATASET_ID,
        request_data,
        dataframe,
    )

    payload = result.model_dump(
        mode="json"
    )

    assert payload["status"] == "success"

    assert (
        payload["execution"]["rows"]
        == [[2150]]
    )


def test_generalizes_to_employee_dataset(
    service,
    provider,
):

    dataframe = pd.DataFrame(
        {
            "employee_id": [1, 2, 3],
            "salary": [1000, 2000, 3000],
        }
    )

    provider.generate.side_effect = [
        generated_sql(
            "SELECT AVG(salary) AS average_salary "
            "FROM sales"
        ),
        llm_response(
            {
                "summary": (
                    "Average salary is 2000."
                ),
                "insights": [],
                "limitations": [],
            }
        ),
    ]

    result = service.analyze(
        "employee-dataset",
        AnalysisRequest(
            question="What is the average salary?"
        ),
        dataframe,
    )

    assert result.status == "success"

    assert result.execution.rows == ((2000.0,),)
