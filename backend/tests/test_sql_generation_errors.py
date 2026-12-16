"""Tests for normalized SQL generation error handling."""

import json
from unittest.mock import Mock

import pytest

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)
from backend.app.services.llm.base import (
    LLMProvider,
    LLMResponse,
    LLMError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMRequestError,
    LLMResponseError,
    LLMTimeoutError,
)
from backend.app.services.prompt_builder import (
    PromptBuildError,
)
from backend.app.services.prompt_security import (
    PromptSecurityError,
)
from backend.app.services.question_validation import (
    QuestionValidationError,
)
from backend.app.services.sql_generation import (
    SQLGenerationService,
)
from backend.app.services.sql_generation_errors import (
    SQLGenerationError,
    SQLGenerationErrorCode,
    SQLGenerationErrorHandler,
)
from backend.app.services.sql_response_parser import (
    SQLResponseParseError,
)


ERROR_CASES = [
    (
        QuestionValidationError,
        SQLGenerationErrorCode.INVALID_QUESTION,
        "The business question is invalid.",
    ),
    (
        PromptBuildError,
        SQLGenerationErrorCode.PROMPT_PREPARATION_FAILED,
        "Unable to prepare the generation prompt.",
    ),
    (
        PromptSecurityError,
        SQLGenerationErrorCode.PROMPT_PREPARATION_FAILED,
        "Unable to prepare the generation prompt.",
    ),
    (
        LLMConfigurationError,
        SQLGenerationErrorCode.PROVIDER_CONFIGURATION_ERROR,
        "The AI provider is not configured correctly.",
    ),
    (
        LLMRateLimitError,
        SQLGenerationErrorCode.PROVIDER_RATE_LIMIT,
        "The AI provider rate limit has been reached.",
    ),
    (
        LLMTimeoutError,
        SQLGenerationErrorCode.PROVIDER_TIMEOUT,
        "The AI provider request timed out.",
    ),
    (
        LLMRequestError,
        SQLGenerationErrorCode.PROVIDER_REQUEST_FAILED,
        "Unable to complete the AI provider request.",
    ),
    (
        LLMResponseError,
        SQLGenerationErrorCode.INVALID_PROVIDER_RESPONSE,
        "The AI provider returned an invalid response.",
    ),
    (
        SQLResponseParseError,
        SQLGenerationErrorCode.INVALID_GENERATED_RESPONSE,
        "The generated response violates the required format.",
    ),
    (
        LLMError,
        SQLGenerationErrorCode.PROVIDER_ERROR,
        "An AI provider error occurred.",
    ),
]


@pytest.fixture
def schema():
    return DatabaseSchema(
        tables=(
            TableSchema(
                table_name="sales",
                columns=(
                    ColumnSchema(
                        column_name="revenue",
                        data_type="BIGINT",
                    ),
                ),
            ),
        ),
    )


@pytest.fixture
def provider():
    return Mock(spec=LLMProvider)


@pytest.fixture
def service(provider):
    return SQLGenerationService(provider=provider)


def make_response(content):
    return LLMResponse(
        content=content,
        provider="mock",
        model="test-model",
    )


@pytest.mark.parametrize(
    "error_type,expected_code,expected_message",
    ERROR_CASES,
)
def test_error_classification(
    error_type,
    expected_code,
    expected_message,
):
    original = error_type("Internal diagnostic.")

    result = SQLGenerationErrorHandler.classify(
        original
    )

    assert isinstance(result, SQLGenerationError)
    assert result.code is expected_code
    assert result.message == expected_message
    assert str(result) == expected_message


@pytest.mark.parametrize(
    "error_type,expected_code,expected_message",
    ERROR_CASES,
)
def test_error_serialization(
    error_type,
    expected_code,
    expected_message,
):
    result = SQLGenerationErrorHandler.classify(
        error_type("Internal diagnostic.")
    )

    assert result.to_dict() == {
        "code": expected_code.value,
        "message": expected_message,
    }

    serialized = json.dumps(result.to_dict())

    assert json.loads(serialized) == result.to_dict()


@pytest.mark.parametrize(
    "error_type,expected_code,expected_message",
    ERROR_CASES,
)
def test_sensitive_error_content_is_not_exposed(
    error_type,
    expected_code,
    expected_message,
):
    secret = "synthetic-private-provider-diagnostic"

    result = SQLGenerationErrorHandler.classify(
        error_type(secret)
    )

    assert secret not in str(result)
    assert secret not in result.message
    assert secret not in json.dumps(result.to_dict())


@pytest.mark.parametrize(
    "error_type",
    [
        ValueError,
        TypeError,
        RuntimeError,
        AttributeError,
    ],
)
def test_unknown_exception_classification(error_type):
    with pytest.raises(
        TypeError,
        match="Unsupported generation exception type.",
    ):
        SQLGenerationErrorHandler.classify(
            error_type("Unexpected error.")
        )


def test_error_codes_are_unique():
    codes = [
        item.value
        for item in SQLGenerationErrorCode
    ]

    assert len(codes) == 9
    assert len(codes) == len(set(codes))


@pytest.mark.parametrize(
    "error_type,expected_code",
    [
        (
            LLMConfigurationError,
            SQLGenerationErrorCode.PROVIDER_CONFIGURATION_ERROR,
        ),
        (
            LLMRateLimitError,
            SQLGenerationErrorCode.PROVIDER_RATE_LIMIT,
        ),
        (
            LLMTimeoutError,
            SQLGenerationErrorCode.PROVIDER_TIMEOUT,
        ),
        (
            LLMRequestError,
            SQLGenerationErrorCode.PROVIDER_REQUEST_FAILED,
        ),
        (
            LLMResponseError,
            SQLGenerationErrorCode.INVALID_PROVIDER_RESPONSE,
        ),
        (
            LLMError,
            SQLGenerationErrorCode.PROVIDER_ERROR,
        ),
    ],
)
def test_provider_failure_integration(
    service,
    provider,
    schema,
    error_type,
    expected_code,
):
    provider.generate.side_effect = error_type(
        "Internal provider diagnostic."
    )

    with pytest.raises(SQLGenerationError) as result:
        service.generate_with_error_handling(
            "Total revenue?",
            schema,
        )

    assert result.value.code is expected_code

    assert "Internal provider diagnostic." not in str(
        result.value
    )

    provider.generate.assert_called_once()


@pytest.mark.parametrize(
    "question",
    [
        "",
        " ",
        None,
        123,
    ],
)
def test_invalid_question_integration(
    service,
    provider,
    schema,
    question,
):
    with pytest.raises(SQLGenerationError) as result:
        service.generate_with_error_handling(
            question,
            schema,
        )

    assert result.value.code is (
        SQLGenerationErrorCode.INVALID_QUESTION
    )

    provider.generate.assert_not_called()


def test_prompt_failure_integration(
    service,
    provider,
):
    empty_schema = DatabaseSchema(tables=())

    with pytest.raises(SQLGenerationError) as result:
        service.generate_with_error_handling(
            "Total revenue?",
            empty_schema,
        )

    assert result.value.code is (
        SQLGenerationErrorCode.PROMPT_PREPARATION_FAILED
    )

    provider.generate.assert_not_called()


@pytest.mark.parametrize(
    "content",
    [
        "",
        "not JSON",
        "{}",
        "[]",
        '{"status":"success"}',
    ],
)
def test_parser_failure_integration(
    service,
    provider,
    schema,
    content,
):
    provider.generate.return_value = make_response(
        content
    )

    with pytest.raises(SQLGenerationError) as result:
        service.generate_with_error_handling(
            "Total revenue?",
            schema,
        )

    assert result.value.code is (
        SQLGenerationErrorCode.INVALID_GENERATED_RESPONSE
    )

    provider.generate.assert_called_once()


@pytest.mark.parametrize(
    "status,sql",
    [
        ("success", "SELECT SUM(revenue) FROM sales;"),
        ("unsupported", None),
        ("clarification_required", None),
    ],
)
def test_normal_outcomes_are_preserved(
    service,
    provider,
    schema,
    status,
    sql,
):
    payload = {
        "status": status,
        "sql": sql,
        "explanation": "Valid response.",
    }

    provider.generate.return_value = make_response(
        json.dumps(payload)
    )

    result = service.generate_with_error_handling(
        "Analyze revenue.",
        schema,
    )

    assert result.model_dump() == payload


@pytest.mark.parametrize(
    "error_type",
    [
        RuntimeError,
        AttributeError,
        TypeError,
    ],
)
def test_programming_errors_are_not_hidden(
    service,
    provider,
    schema,
    error_type,
):
    provider.generate.side_effect = error_type(
        "Unexpected programming error."
    )

    with pytest.raises(
        error_type,
        match="Unexpected programming error.",
    ):
        service.generate_with_error_handling(
            "Total revenue?",
            schema,
        )


def test_original_generation_method_is_preserved(
    service,
    provider,
    schema,
):
    provider.generate.side_effect = LLMTimeoutError(
        "Original timeout."
    )

    with pytest.raises(
        LLMTimeoutError,
        match="Original timeout.",
    ):
        service.generate(
            "Total revenue?",
            schema,
        )


def test_exception_context_display_is_suppressed(
    service,
    provider,
    schema,
):
    provider.generate.side_effect = LLMRequestError(
        "Synthetic private diagnostic."
    )

    with pytest.raises(SQLGenerationError) as result:
        service.generate_with_error_handling(
            "Total revenue?",
            schema,
        )

    assert result.value.__suppress_context__ is True


def test_few_shot_selection_is_forwarded(
    service,
    provider,
    schema,
):
    from backend.app.prompts.few_shot import (
        FEW_SHOT_SYSTEM_PROMPT,
    )

    provider.generate.return_value = make_response(
        json.dumps({
            "status": "success",
            "sql": "SELECT 1;",
            "explanation": "Test response.",
        })
    )

    response = service.generate_with_error_handling(
        "Total revenue?",
        schema,
        include_examples=True,
    )

    assert response.is_success

    assert provider.generate.call_args.kwargs[
        "system_prompt"
    ] == FEW_SHOT_SYSTEM_PROMPT


def test_recovery_after_classified_failure(
    service,
    provider,
    schema,
):
    provider.generate.side_effect = [
        LLMTimeoutError("Simulated timeout."),
        make_response(
            json.dumps({
                "status": "success",
                "sql": "SELECT 1;",
                "explanation": "Valid response.",
            })
        ),
    ]

    with pytest.raises(SQLGenerationError):
        service.generate_with_error_handling(
            "Total revenue?",
            schema,
        )

    response = service.generate_with_error_handling(
        "Total revenue?",
        schema,
    )

    assert response.is_success
    assert provider.generate.call_count == 2
