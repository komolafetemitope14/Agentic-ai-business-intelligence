"""Tests for strict JSON parsing of LLM responses."""

import json

import pytest

from backend.app.schemas.sql_generation import (
    SQLGenerationResponse,
)
from backend.app.services.sql_response_parser import (
    MAX_RAW_RESPONSE_CHARACTERS,
    SQLResponseParseError,
    SQLResponseParser,
)


@pytest.fixture
def parser():
    return SQLResponseParser()


@pytest.fixture
def valid_payload():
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
def test_valid_responses(parser, status, sql):
    payload = {
        "status": status,
        "sql": sql,
        "explanation": "Valid explanation.",
    }

    response = parser.parse(json.dumps(payload))

    assert isinstance(response, SQLGenerationResponse)
    assert response.model_dump() == payload


@pytest.mark.parametrize(
    "content",
    [
        None,
        123,
        True,
        [],
        {},
        b'{"status":"success"}',
    ],
)
def test_non_string_response(parser, content):
    with pytest.raises(
        SQLResponseParseError,
        match="LLM response must be a string.",
    ):
        parser.parse(content)


@pytest.mark.parametrize(
    "content",
    [
        "",
        " ",
        "\n\t",
    ],
)
def test_empty_response(parser, content):
    with pytest.raises(
        SQLResponseParseError,
        match="LLM response cannot be empty.",
    ):
        parser.parse(content)


@pytest.mark.parametrize(
    "content",
    [
        "{",
        '{"status":',
        '{"status":"success",}',
        "{'status':'success'}",
        "not JSON",
        "{} {}",
        '{"status":"success"} trailing text',
        '```json\n{}\n```',
        'Here is the response: {}',
        '{"sql":"invalid\\qescape"}',
    ],
)
def test_invalid_json(parser, content):
    with pytest.raises(
        SQLResponseParseError,
        match="LLM response contains invalid JSON.",
    ):
        parser.parse(content)


@pytest.mark.parametrize(
    "content",
    [
        "[]",
        "[1,2,3]",
        "null",
        "true",
        "false",
        "123",
        "1.5",
        '"plain text"',
    ],
)
def test_non_object_json(parser, content):
    with pytest.raises(
        SQLResponseParseError,
        match="LLM response must contain a JSON object.",
    ):
        parser.parse(content)


@pytest.mark.parametrize(
    "content",
    [
        '{"status":"success","status":"unsupported"}',
        '{"sql":"SELECT 1;","sql":"SELECT 2;"}',
        '{"explanation":"First","explanation":"Second"}',
        '{"outer":{"key":1,"key":2}}',
        r'{"status":"success","\u0073tatus":"unsupported"}',
    ],
)
def test_duplicate_keys(parser, content):
    with pytest.raises(
        SQLResponseParseError,
        match="JSON response contains duplicate keys.",
    ):
        parser.parse(content)


@pytest.mark.parametrize(
    "constant",
    [
        "NaN",
        "Infinity",
        "-Infinity",
    ],
)
def test_invalid_json_constants(parser, constant):
    content = '{"value":' + constant + '}'

    with pytest.raises(
        SQLResponseParseError,
        match="JSON response contains an invalid constant.",
    ):
        parser.parse(content)


@pytest.mark.parametrize(
    "field",
    [
        "status",
        "sql",
        "explanation",
    ],
)
def test_missing_fields(parser, valid_payload, field):
    del valid_payload[field]

    with pytest.raises(
        SQLResponseParseError,
        match="LLM response violates the SQL generation contract.",
    ):
        parser.parse(json.dumps(valid_payload))


@pytest.mark.parametrize(
    "changes",
    [
        {"status": "completed"},
        {"sql": None},
        {"sql": 123},
        {"sql": " "},
        {"explanation": ""},
        {"explanation": None},
        {"confidence": 0.95},
        {"status": "unsupported"},
        {"status": "clarification_required"},
    ],
)
def test_invalid_response_contract(
    parser,
    valid_payload,
    changes,
):
    valid_payload.update(changes)

    with pytest.raises(
        SQLResponseParseError,
        match="LLM response violates the SQL generation contract.",
    ):
        parser.parse(json.dumps(valid_payload))


def test_outer_whitespace(parser, valid_payload):
    content = "\n  " + json.dumps(valid_payload) + "\t "

    response = parser.parse(content)

    assert response.model_dump() == valid_payload


def test_unicode_response(parser, valid_payload):
    valid_payload["explanation"] = (
        "Calculates revenue in ₦ where applicable."
    )

    response = parser.parse(
        json.dumps(valid_payload, ensure_ascii=False)
    )

    assert response.explanation == valid_payload["explanation"]


def test_escaped_json_characters(parser, valid_payload):
    valid_payload["sql"] = (
        'SELECT "revenue"\nFROM "sales";'
    )

    response = parser.parse(json.dumps(valid_payload))

    assert response.sql == valid_payload["sql"]


def test_response_at_maximum_size(parser, valid_payload):
    content = json.dumps(valid_payload)

    content += " " * (
        MAX_RAW_RESPONSE_CHARACTERS - len(content)
    )

    assert len(content) == MAX_RAW_RESPONSE_CHARACTERS

    response = parser.parse(content)

    assert response.model_dump() == valid_payload


def test_response_above_maximum_size(parser):
    content = "x" * (
        MAX_RAW_RESPONSE_CHARACTERS + 1
    )

    with pytest.raises(
        SQLResponseParseError,
        match="LLM response exceeds the maximum size.",
    ):
        parser.parse(content)


def test_excessively_nested_json(parser):
    content = "[" * 10_000 + "0" + "]" * 10_000

    with pytest.raises(
        SQLResponseParseError,
        match="LLM response contains invalid JSON.",
    ):
        parser.parse(content)


def test_malformed_error_does_not_expose_content(parser):
    secret = "synthetic-private-response"

    content = '{"sql":"' + secret

    with pytest.raises(SQLResponseParseError) as error:
        parser.parse(content)

    assert secret not in str(error.value)


def test_contract_error_does_not_expose_content(
    parser,
    valid_payload,
):
    secret = "synthetic-private-response"

    valid_payload["sql"] = {"private": secret}

    with pytest.raises(SQLResponseParseError) as error:
        parser.parse(json.dumps(valid_payload))

    assert secret not in str(error.value)


def test_duplicate_error_does_not_expose_key(parser):
    secret = "synthetic-private-key"

    content = (
        '{"' + secret + '":1,"' + secret + '":2}'
    )

    with pytest.raises(SQLResponseParseError) as error:
        parser.parse(content)

    assert secret not in str(error.value)


def test_parser_does_not_authorize_sql(parser):
    content = json.dumps({
        "status": "success",
        "sql": "DROP TABLE sales;",
        "explanation": "Attempts to modify the database.",
    })

    response = parser.parse(content)

    assert response.is_success
    assert response.sql == "DROP TABLE sales;"
