"""Tests for structured SQL generation response models."""

import pytest

from pydantic import ValidationError

from backend.app.schemas.sql_generation import (
    MAX_EXPLANATION_CHARACTERS,
    MAX_SQL_CHARACTERS,
    SQLGenerationResponse,
)


@pytest.fixture
def valid_payload():
    """Return a valid SQL generation response."""

    return {
        "status": "success",
        "sql": "SELECT SUM(revenue) FROM sales;",
        "explanation": "Calculates total revenue.",
    }


@pytest.mark.parametrize(
    "status,sql",
    [
        ("success", "SELECT 1;"),
        ("unsupported", None),
        ("clarification_required", None),
    ],
)
def test_valid_response_statuses(status, sql):
    response = SQLGenerationResponse(
        status=status,
        sql=sql,
        explanation="Valid explanation.",
    )

    assert response.status == status
    assert response.sql == sql


@pytest.mark.parametrize(
    "status",
    [
        "error",
        "completed",
        "pending",
        "SUCCESS",
        "",
        None,
        123,
        True,
    ],
)
def test_invalid_status(status, valid_payload):
    valid_payload["status"] = status

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


@pytest.mark.parametrize(
    "field",
    [
        "status",
        "sql",
        "explanation",
    ],
)
def test_required_fields(field, valid_payload):
    del valid_payload[field]

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


@pytest.mark.parametrize(
    "sql",
    [
        None,
        "",
        " ",
        "\n\t",
        123,
        True,
        [],
        {},
        b"SELECT 1;",
    ],
)
def test_invalid_success_sql(sql, valid_payload):
    valid_payload["sql"] = sql

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


@pytest.mark.parametrize(
    "status",
    [
        "unsupported",
        "clarification_required",
    ],
)
@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1;",
        "SELECT * FROM sales;",
        "DROP TABLE sales;",
    ],
)
def test_non_success_rejects_sql(status, sql):
    with pytest.raises(ValidationError):
        SQLGenerationResponse(
            status=status,
            sql=sql,
            explanation="Request not supported.",
        )


@pytest.mark.parametrize(
    "explanation",
    [
        None,
        "",
        " ",
        "\n\t",
        123,
        True,
        [],
        {},
        b"Explanation",
    ],
)
def test_invalid_explanation(
    explanation,
    valid_payload,
):
    valid_payload["explanation"] = explanation

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


@pytest.mark.parametrize(
    "field",
    [
        "confidence",
        "provider",
        "model",
        "result",
        "extra",
    ],
)
def test_unexpected_fields(field, valid_payload):
    valid_payload[field] = "Unexpected value"

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


def test_sql_at_maximum_length(valid_payload):
    valid_payload["sql"] = "x" * MAX_SQL_CHARACTERS

    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    assert len(response.sql) == MAX_SQL_CHARACTERS


def test_sql_above_maximum_length(valid_payload):
    valid_payload["sql"] = "x" * (
        MAX_SQL_CHARACTERS + 1
    )

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


def test_explanation_at_maximum_length(valid_payload):
    valid_payload["explanation"] = (
        "x" * MAX_EXPLANATION_CHARACTERS
    )

    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    assert (
        len(response.explanation)
        == MAX_EXPLANATION_CHARACTERS
    )


def test_explanation_above_maximum_length(
    valid_payload,
):
    valid_payload["explanation"] = "x" * (
        MAX_EXPLANATION_CHARACTERS + 1
    )

    with pytest.raises(ValidationError):
        SQLGenerationResponse.model_validate(
            valid_payload
        )


def test_sql_whitespace_normalization(valid_payload):
    valid_payload["sql"] = " \n SELECT 1; \t "

    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    assert response.sql == "SELECT 1;"


def test_explanation_whitespace_normalization(
    valid_payload,
):
    valid_payload["explanation"] = (
        "  Calculates total revenue. \n"
    )

    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    assert (
        response.explanation
        == "Calculates total revenue."
    )


def test_sql_internal_whitespace_preserved(
    valid_payload,
):
    valid_payload["sql"] = (
        "SELECT\n    SUM(revenue)\nFROM sales;"
    )

    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    assert response.sql == valid_payload["sql"]


@pytest.mark.parametrize(
    "status,sql,expected",
    [
        (
            "success",
            "SELECT 1;",
            (True, False, False),
        ),
        (
            "unsupported",
            None,
            (False, False, True),
        ),
        (
            "clarification_required",
            None,
            (False, True, False),
        ),
    ],
)
def test_response_properties(status, sql, expected):
    response = SQLGenerationResponse(
        status=status,
        sql=sql,
        explanation="Valid explanation.",
    )

    actual = (
        response.is_success,
        response.requires_clarification,
        response.is_unsupported,
    )

    assert actual == expected


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "unsupported"),
        ("sql", "SELECT 2;"),
        ("explanation", "Modified explanation."),
    ],
)
def test_response_is_immutable(
    field,
    value,
    valid_payload,
):
    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    with pytest.raises(ValidationError):
        setattr(response, field, value)


def test_response_serialization(valid_payload):
    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    assert response.model_dump() == valid_payload


def test_json_round_trip(valid_payload):
    response = SQLGenerationResponse.model_validate(
        valid_payload
    )

    restored = SQLGenerationResponse.model_validate_json(
        response.model_dump_json()
    )

    assert restored == response


def test_validation_error_hides_input(valid_payload):
    secret = "synthetic-sensitive-test-value"

    valid_payload["sql"] = {
        "secret": secret,
    }

    with pytest.raises(ValidationError) as error:
        SQLGenerationResponse.model_validate(
            valid_payload
        )

    assert secret not in str(error.value)


def test_structural_validation_is_not_sql_security():
    response = SQLGenerationResponse(
        status="success",
        sql="DROP TABLE sales;",
        explanation="Attempts to modify the database.",
    )

    assert response.is_success
    assert response.sql == "DROP TABLE sales;"
