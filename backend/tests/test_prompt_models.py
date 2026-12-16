import pytest

from pydantic import ValidationError

from backend.app.schemas.database import (
    ColumnSchema,
    TableSchema,
    DatabaseSchema,
)

from backend.app.schemas.prompt import (
    BusinessQuestion,
    FewShotExample,
    TextToSQLPromptRequest,
    LLMPrompt,
    MAX_QUESTION_CHARACTERS,
    MAX_EXAMPLE_SQL_CHARACTERS,
    MAX_SYSTEM_PROMPT_CHARACTERS,
    MAX_USER_PROMPT_CHARACTERS,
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
                        data_type="BIGINT"
                    ),
                )
            ),
        )
    )


@pytest.fixture
def business_question():

    return BusinessQuestion(
        question="What is our total revenue?"
    )


@pytest.fixture
def llm_prompt():

    return LLMPrompt(
        system_prompt="Generate read-only DuckDB SQL.",
        user_prompt="What is our total revenue?"
    )


# Business question tests


def test_valid_business_question():

    question = BusinessQuestion(
        question="What is our total revenue?"
    )

    assert question.question == "What is our total revenue?"


def test_question_normalizes_whitespace():

    question = BusinessQuestion(
        question="  What is our total revenue?  "
    )

    assert question.question == "What is our total revenue?"


@pytest.mark.parametrize(
    "value",
    ["", " ", "\t\n"]
)
def test_rejects_blank_question(value):

    with pytest.raises(ValidationError):
        BusinessQuestion(question=value)


@pytest.mark.parametrize(
    "value",
    [None, 123, True, [], {}]
)
def test_rejects_invalid_question_types(value):

    with pytest.raises(ValidationError):
        BusinessQuestion(question=value)


def test_accepts_maximum_question_length():

    question = BusinessQuestion(
        question="a" * MAX_QUESTION_CHARACTERS
    )

    assert len(question.question) == MAX_QUESTION_CHARACTERS


def test_rejects_excessive_question_length():

    with pytest.raises(ValidationError):
        BusinessQuestion(
            question="a" * (MAX_QUESTION_CHARACTERS + 1)
        )


def test_accepts_international_question():

    question = BusinessQuestion(
        question="Quel est le chiffre d’affaires total en ₦ ?"
    )

    assert "₦" in question.question


def test_rejects_extra_question_fields():

    with pytest.raises(ValidationError):
        BusinessQuestion(
            question="Total revenue?",
            unexpected="value"
        )


def test_business_question_is_frozen(business_question):

    with pytest.raises(ValidationError):
        business_question.question = "Changed question"


# Few-shot example tests


def test_valid_few_shot_example(business_question):

    example = FewShotExample(
        question=business_question,
        sql="SELECT SUM(revenue) FROM sales;"
    )

    assert example.question == business_question

    assert example.sql == "SELECT SUM(revenue) FROM sales;"


@pytest.mark.parametrize(
    "value",
    ["", " ", "\t\n"]
)
def test_rejects_blank_example_sql(
    business_question,
    value
):

    with pytest.raises(ValidationError):
        FewShotExample(
            question=business_question,
            sql=value
        )


def test_rejects_invalid_example_sql_type(business_question):

    with pytest.raises(ValidationError):
        FewShotExample(
            question=business_question,
            sql=123
        )


def test_accepts_maximum_example_sql_length(
    business_question
):

    example = FewShotExample(
        question=business_question,
        sql="a" * MAX_EXAMPLE_SQL_CHARACTERS
    )

    assert len(example.sql) == MAX_EXAMPLE_SQL_CHARACTERS


def test_rejects_excessive_example_sql_length(
    business_question
):

    with pytest.raises(ValidationError):
        FewShotExample(
            question=business_question,
            sql="a" * (MAX_EXAMPLE_SQL_CHARACTERS + 1)
        )


def test_example_preserves_sql_formatting(business_question):

    sql = "SELECT SUM(revenue)\nFROM sales;"

    example = FewShotExample(
        question=business_question,
        sql=sql
    )

    assert example.sql == sql


def test_example_rejects_extra_fields(business_question):

    with pytest.raises(ValidationError):
        FewShotExample(
            question=business_question,
            sql="SELECT 1;",
            unexpected=True
        )


def test_example_is_frozen(business_question):

    example = FewShotExample(
        question=business_question,
        sql="SELECT 1;"
    )

    with pytest.raises(ValidationError):
        example.sql = "SELECT 2;"


# Prompt request tests


def test_valid_prompt_request(
    business_question,
    database_schema
):

    request = TextToSQLPromptRequest(
        question=business_question,
        database_schema=database_schema
    )

    assert request.question == business_question

    assert request.database_schema == database_schema


def test_rejects_empty_database_schema(business_question):

    with pytest.raises(ValidationError):
        TextToSQLPromptRequest(
            question=business_question,
            database_schema=DatabaseSchema()
        )


def test_rejects_invalid_database_schema(business_question):

    with pytest.raises(ValidationError):
        TextToSQLPromptRequest(
            question=business_question,
            database_schema="invalid"
        )


def test_rejects_invalid_question_in_request(database_schema):

    with pytest.raises(ValidationError):
        TextToSQLPromptRequest(
            question="Unstructured question",
            database_schema=database_schema
        )


def test_prompt_request_rejects_extra_fields(
    business_question,
    database_schema
):

    with pytest.raises(ValidationError):
        TextToSQLPromptRequest(
            question=business_question,
            database_schema=database_schema,
            unexpected=True
        )


def test_prompt_request_is_frozen(
    business_question,
    database_schema
):

    request = TextToSQLPromptRequest(
        question=business_question,
        database_schema=database_schema
    )

    with pytest.raises(ValidationError):
        request.question = BusinessQuestion(
            question="Changed question"
        )


def test_prompt_request_json_round_trip(
    business_question,
    database_schema
):

    request = TextToSQLPromptRequest(
        question=business_question,
        database_schema=database_schema
    )

    restored = TextToSQLPromptRequest.model_validate_json(
        request.model_dump_json()
    )

    assert restored == request


# LLM prompt tests


def test_valid_llm_prompt(llm_prompt):

    assert llm_prompt.system_prompt == (
        "Generate read-only DuckDB SQL."
    )

    assert llm_prompt.user_prompt == (
        "What is our total revenue?"
    )


def test_default_prompt_version(llm_prompt):

    assert llm_prompt.version == "1.0.0"


def test_custom_prompt_version():

    prompt = LLMPrompt(
        system_prompt="System instructions",
        user_prompt="Business question",
        version="2.1.0"
    )

    assert prompt.version == "2.1.0"


@pytest.mark.parametrize(
    "version",
    ["", "v1", "1", "1.0", "1.0.0-beta", "invalid"]
)
def test_rejects_invalid_prompt_version(version):

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt="System instructions",
            user_prompt="Business question",
            version=version
        )


@pytest.mark.parametrize(
    "value",
    ["", " ", "\t\n"]
)
def test_rejects_blank_system_prompt(value):

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt=value,
            user_prompt="Business question"
        )


@pytest.mark.parametrize(
    "value",
    ["", " ", "\t\n"]
)
def test_rejects_blank_user_prompt(value):

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt="System instructions",
            user_prompt=value
        )


def test_rejects_invalid_system_prompt_type():

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt=123,
            user_prompt="Business question"
        )


def test_rejects_invalid_user_prompt_type():

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt="System instructions",
            user_prompt=None
        )


def test_accepts_maximum_system_prompt_length():

    prompt = LLMPrompt(
        system_prompt="a" * MAX_SYSTEM_PROMPT_CHARACTERS,
        user_prompt="Business question"
    )

    assert len(
        prompt.system_prompt
    ) == MAX_SYSTEM_PROMPT_CHARACTERS


def test_rejects_excessive_system_prompt_length():

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt="a" * (
                MAX_SYSTEM_PROMPT_CHARACTERS + 1
            ),
            user_prompt="Business question"
        )


def test_accepts_maximum_user_prompt_length():

    prompt = LLMPrompt(
        system_prompt="System instructions",
        user_prompt="a" * MAX_USER_PROMPT_CHARACTERS
    )

    assert len(
        prompt.user_prompt
    ) == MAX_USER_PROMPT_CHARACTERS


def test_rejects_excessive_user_prompt_length():

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt="System instructions",
            user_prompt="a" * (
                MAX_USER_PROMPT_CHARACTERS + 1
            )
        )


def test_prompt_total_characters(llm_prompt):

    assert llm_prompt.total_characters == (
        len(llm_prompt.system_prompt)
        + len(llm_prompt.user_prompt)
    )


def test_prompt_preserves_formatting():

    system_prompt = "Instruction one.\nInstruction two."

    user_prompt = "  Business question  "

    prompt = LLMPrompt(
        system_prompt=system_prompt,
        user_prompt=user_prompt
    )

    assert prompt.system_prompt == system_prompt

    assert prompt.user_prompt == user_prompt


def test_prompt_rejects_extra_fields():

    with pytest.raises(ValidationError):
        LLMPrompt(
            system_prompt="System instructions",
            user_prompt="Business question",
            unexpected=True
        )


def test_llm_prompt_is_frozen(llm_prompt):

    with pytest.raises(ValidationError):
        llm_prompt.system_prompt = "Changed instructions"


def test_llm_prompt_json_round_trip(llm_prompt):

    restored = LLMPrompt.model_validate_json(
        llm_prompt.model_dump_json()
    )

    assert restored == llm_prompt
