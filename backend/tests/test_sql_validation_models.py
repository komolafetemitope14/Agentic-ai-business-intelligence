
import pytest

from pydantic import ValidationError

from backend.app.schemas.database import (
    ColumnSchema,
    DatabaseSchema,
    TableSchema,
)

from backend.app.schemas.sql_generation import MAX_SQL_CHARACTERS

from backend.app.schemas.sql_validation import (
    MAX_VIOLATION_MESSAGE_CHARACTERS,
    SQLValidationErrorCode,
    SQLValidationRequest,
    SQLValidationResult,
    SQLValidationViolation,
)


@pytest.fixture
def database_schema():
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
def violation():
    return SQLValidationViolation(
        code=SQLValidationErrorCode.PROHIBITED_OPERATION,
        message="The SQL operation is prohibited.",
    )


@pytest.mark.parametrize(
    "code",
    list(SQLValidationErrorCode),
)
def test_all_error_codes(code):
    violation = SQLValidationViolation(
        code=code,
        message="Validation failed.",
    )

    assert violation.code == code


def test_violation_message_normalization():
    violation = SQLValidationViolation(
        code=SQLValidationErrorCode.INVALID_SQL,
        message="  Invalid SQL.  ",
    )

    assert violation.message == "Invalid SQL."


@pytest.mark.parametrize(
    "message",
    [
        "",
        " ",
        "\n\t",
        None,
        123,
        "x" * (MAX_VIOLATION_MESSAGE_CHARACTERS + 1),
    ],
)
def test_invalid_violation_messages(message):
    with pytest.raises(ValidationError):
        SQLValidationViolation(
            code=SQLValidationErrorCode.INVALID_SQL,
            message=message,
        )


def test_unknown_error_code():
    with pytest.raises(ValidationError):
        SQLValidationViolation(
            code="unknown_error",
            message="Invalid SQL.",
        )


def test_violation_rejects_extra_fields():
    with pytest.raises(ValidationError):
        SQLValidationViolation(
            code=SQLValidationErrorCode.INVALID_SQL,
            message="Invalid SQL.",
            unexpected=True,
        )


def test_violation_is_frozen(violation):
    with pytest.raises(ValidationError):
        violation.message = "Changed message."


def test_valid_request(database_schema):
    request = SQLValidationRequest(
        sql="SELECT SUM(revenue) FROM sales;",
        database_schema=database_schema,
    )

    assert request.sql == (
        "SELECT SUM(revenue) FROM sales;"
    )

    assert request.database_schema == database_schema


def test_request_normalizes_sql(database_schema):
    request = SQLValidationRequest(
        sql="  SELECT revenue FROM sales; \n",
        database_schema=database_schema,
    )

    assert request.sql == "SELECT revenue FROM sales;"


@pytest.mark.parametrize(
    "sql",
    [
        "",
        " ",
        "\n\t",
        None,
        123,
        [],
        {},
        "x" * (MAX_SQL_CHARACTERS + 1),
    ],
)
def test_invalid_request_sql(sql, database_schema):
    with pytest.raises(ValidationError):
        SQLValidationRequest(
            sql=sql,
            database_schema=database_schema,
        )


def test_request_accepts_maximum_sql_length(database_schema):
    request = SQLValidationRequest(
        sql="x" * MAX_SQL_CHARACTERS,
        database_schema=database_schema,
    )

    assert len(request.sql) == MAX_SQL_CHARACTERS


def test_request_rejects_empty_schema():
    with pytest.raises(ValidationError):
        SQLValidationRequest(
            sql="SELECT 1;",
            database_schema=DatabaseSchema(),
        )


def test_request_rejects_missing_schema():
    with pytest.raises(ValidationError):
        SQLValidationRequest(
            sql="SELECT 1;",
        )


def test_request_rejects_missing_sql(database_schema):
    with pytest.raises(ValidationError):
        SQLValidationRequest(
            database_schema=database_schema,
        )


def test_request_rejects_extra_fields(database_schema):
    with pytest.raises(ValidationError):
        SQLValidationRequest(
            sql="SELECT revenue FROM sales;",
            database_schema=database_schema,
            unexpected=True,
        )


def test_request_is_frozen(database_schema):
    request = SQLValidationRequest(
        sql="SELECT revenue FROM sales;",
        database_schema=database_schema,
    )

    with pytest.raises(ValidationError):
        request.sql = "SELECT 1;"


def test_request_is_not_sql_authorization(database_schema):
    request = SQLValidationRequest(
        sql="DELETE FROM sales;",
        database_schema=database_schema,
    )

    assert request.sql == "DELETE FROM sales;"


def test_valid_result():
    result = SQLValidationResult(
        status="valid",
        normalized_sql="SELECT revenue FROM sales;",
    )

    assert result.is_valid
    assert not result.is_invalid
    assert result.violation_count == 0
    assert result.violations == ()


def test_invalid_result(violation):
    result = SQLValidationResult(
        status="invalid",
        normalized_sql=None,
        violations=(violation,),
    )

    assert result.is_invalid
    assert not result.is_valid
    assert result.normalized_sql is None
    assert result.violation_count == 1


def test_multiple_violations(violation):
    second_violation = SQLValidationViolation(
        code=SQLValidationErrorCode.UNAUTHORIZED_TABLE,
        message="The table is not authorized.",
    )

    result = SQLValidationResult(
        status="invalid",
        normalized_sql=None,
        violations=(
            violation,
            second_violation,
        ),
    )

    assert result.violation_count == 2


def test_normalized_sql_whitespace():
    result = SQLValidationResult(
        status="valid",
        normalized_sql="  SELECT 1;  ",
    )

    assert result.normalized_sql == "SELECT 1;"


@pytest.mark.parametrize(
    "sql",
    [
        "",
        " ",
        "\n\t",
        123,
        [],
        "x" * (MAX_SQL_CHARACTERS + 1),
    ],
)
def test_invalid_normalized_sql(sql):
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="valid",
            normalized_sql=sql,
        )


def test_valid_result_requires_sql():
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="valid",
            normalized_sql=None,
        )


def test_valid_result_rejects_violations(violation):
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="valid",
            normalized_sql="SELECT 1;",
            violations=(violation,),
        )


def test_invalid_result_rejects_sql(violation):
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="invalid",
            normalized_sql="SELECT 1;",
            violations=(violation,),
        )


def test_invalid_result_requires_violations():
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="invalid",
            normalized_sql=None,
        )


@pytest.mark.parametrize(
    "status",
    [
        "success",
        "failed",
        "VALID",
        "",
        None,
        123,
    ],
)
def test_unknown_result_status(status):
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status=status,
            normalized_sql="SELECT 1;",
        )


def test_result_requires_normalized_sql_field():
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="valid",
        )


def test_result_rejects_extra_fields():
    with pytest.raises(ValidationError):
        SQLValidationResult(
            status="valid",
            normalized_sql="SELECT 1;",
            unexpected=True,
        )


def test_result_is_frozen():
    result = SQLValidationResult(
        status="valid",
        normalized_sql="SELECT 1;",
    )

    with pytest.raises(ValidationError):
        result.status = "invalid"


def test_valid_result_json_round_trip():
    original = SQLValidationResult(
        status="valid",
        normalized_sql="SELECT revenue FROM sales;",
    )

    restored = SQLValidationResult.model_validate_json(
        original.model_dump_json()
    )

    assert restored == original


def test_invalid_result_json_round_trip(violation):
    original = SQLValidationResult(
        status="invalid",
        normalized_sql=None,
        violations=(violation,),
    )

    restored = SQLValidationResult.model_validate_json(
        original.model_dump_json()
    )

    assert restored == original


def test_request_json_round_trip(database_schema):
    original = SQLValidationRequest(
        sql="SELECT revenue FROM sales;",
        database_schema=database_schema,
    )

    restored = SQLValidationRequest.model_validate_json(
        original.model_dump_json()
    )

    assert restored == original


def test_result_contract_does_not_prove_sql_safety():
    result = SQLValidationResult(
        status="valid",
        normalized_sql="DELETE FROM sales;",
    )

    assert result.is_valid

