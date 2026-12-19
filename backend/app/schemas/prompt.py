from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from backend.app.schemas.database import DatabaseSchema


MAX_QUESTION_CHARACTERS = 2_000

MAX_EXAMPLE_SQL_CHARACTERS = 4_000

MAX_SYSTEM_PROMPT_CHARACTERS = 12_000

MAX_USER_PROMPT_CHARACTERS = 32_000

MAX_PROMPT_VERSION_CHARACTERS = 32


class BusinessQuestion(BaseModel):
    """Represent a validated natural-language business question."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True
    )

    question: str = Field(
        min_length=1,
        max_length=MAX_QUESTION_CHARACTERS
    )

    @field_validator("question", mode="before")
    @classmethod
    def normalize_question(cls, value):

        if not isinstance(value, str):
            return value

        value = value.strip()

        if not value:
            raise ValueError(
                "Business question cannot be blank."
            )

        return value


class FewShotExample(BaseModel):
    """Represent an example question-to-SQL transformation."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True
    )

    question: BusinessQuestion

    sql: str = Field(
        min_length=1,
        max_length=MAX_EXAMPLE_SQL_CHARACTERS
    )

    @field_validator("sql")
    @classmethod
    def validate_sql_example(cls, value: str) -> str:

        if not value.strip():
            raise ValueError(
                "Example SQL cannot be blank."
            )

        return value


class TextToSQLPromptRequest(BaseModel):
    """Represent the inputs required to construct a SQL prompt."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True
    )

    question: BusinessQuestion

    database_schema: DatabaseSchema

    @field_validator("database_schema")
    @classmethod
    def validate_database_schema(
        cls,
        value: DatabaseSchema
    ) -> DatabaseSchema:

        if not value.tables:
            raise ValueError(
                "Database schema must contain at least one table."
            )

        return value


class LLMPrompt(BaseModel):
    """Represent a complete provider-independent LLM prompt."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
        hide_input_in_errors=True
    )

    system_prompt: str = Field(
        min_length=1,
        max_length=MAX_SYSTEM_PROMPT_CHARACTERS
    )

    user_prompt: str = Field(
        min_length=1,
        max_length=MAX_USER_PROMPT_CHARACTERS
    )

    version: str = Field(
        default="1.0.0",
        min_length=1,
        max_length=MAX_PROMPT_VERSION_CHARACTERS,
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$"
    )

    @field_validator("system_prompt", "user_prompt")
    @classmethod
    def validate_prompt_content(cls, value: str) -> str:

        if not value.strip():
            raise ValueError(
                "Prompt content cannot be blank."
            )

        return value

    @property
    def total_characters(self) -> int:
        """Return the combined system and user prompt length."""

        return len(self.system_prompt) + len(self.user_prompt)
