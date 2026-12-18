from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from backend.app.core.config import PROJECT_ROOT


BENCHMARK_PATH = (
    PROJECT_ROOT
    / "data"
    / "evaluation"
    / "benchmark-v1.json"
)


ScalarValue = str | int | float | bool | None


class BenchmarkModel(BaseModel):
    """Shared strict benchmark configuration."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )


class SQLBenchmarkCase(BenchmarkModel):
    """Expected numerical and tabular query results."""

    case_id: str = Field(
        pattern=r"^sql-[0-9]{3}$",
    )

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    expected_columns: list[str] = Field(
        min_length=1,
    )

    expected_rows: list[list[ScalarValue]]

    ordered: bool = False

    @model_validator(mode="after")
    def validate_expected_results(self):

        columns = self.expected_columns

        if len(columns) != len(set(columns)):
            raise ValueError(
                "Expected column names must be unique."
            )

        if any(
            not column.strip()
            for column in columns
        ):
            raise ValueError(
                "Expected column names cannot be empty."
            )

        if any(
            len(row) != len(columns)
            for row in self.expected_rows
        ):
            raise ValueError(
                "Expected rows must match the column count."
            )

        return self


class RetrievalBenchmarkCase(BenchmarkModel):
    """Expected document retrieval or abstention."""

    case_id: str = Field(
        pattern=r"^rag-[0-9]{3}$",
    )

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    expected_filenames: list[str]

    expect_abstention: bool = False

    top_k: int = Field(
        default=3,
        ge=1,
        le=20,
    )

    score_threshold: float = Field(
        default=0.25,
        ge=0.0,
        le=1.0,
    )

    @model_validator(mode="after")
    def validate_expected_documents(self):

        filenames = self.expected_filenames

        if len(filenames) != len(set(filenames)):
            raise ValueError(
                "Expected filenames must be unique."
            )

        if self.expect_abstention and filenames:
            raise ValueError(
                "Abstention cannot require matching documents."
            )

        if not self.expect_abstention and not filenames:
            raise ValueError(
                "Retrieval cases require expected documents."
            )

        for filename in filenames:

            path = Path(filename)

            if (
                path.name != filename
                or path.suffix not in (
                    ".txt",
                    ".md",
                    ".pdf",
                )
            ):
                raise ValueError(
                    "Expected sources must be valid filenames."
                )

        return self


class AgentBenchmarkCase(BenchmarkModel):
    """Expected and permitted agent tool selections."""

    case_id: str = Field(
        pattern=r"^agent-[0-9]{3}$",
    )

    objective: str = Field(
        min_length=1,
        max_length=2000,
    )

    required_tools: list[str] = Field(
        min_length=1,
    )

    allowed_tools: list[str] = Field(
        min_length=1,
    )

    @model_validator(mode="after")
    def validate_tool_requirements(self):

        required = set(self.required_tools)

        allowed = set(self.allowed_tools)

        if len(required) != len(self.required_tools):
            raise ValueError(
                "Required tools cannot contain duplicates."
            )

        if len(allowed) != len(self.allowed_tools):
            raise ValueError(
                "Allowed tools cannot contain duplicates."
            )

        if not required.issubset(allowed):
            raise ValueError(
                "Required tools must also be allowed."
            )

        return self


class BenchmarkSuite(BenchmarkModel):
    """Versioned collection of evaluation cases."""

    version: str = Field(
        pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$",
    )

    name: str = Field(
        min_length=1,
    )

    dataset_file: Literal[
        "data/samples/sales.csv"
    ]

    knowledge_directory: Literal[
        "data/samples/knowledge"
    ]

    sql_cases: list[SQLBenchmarkCase] = Field(
        min_length=1,
    )

    retrieval_cases: list[RetrievalBenchmarkCase] = Field(
        min_length=1,
    )

    agent_cases: list[AgentBenchmarkCase] = Field(
        min_length=1,
    )

    @model_validator(mode="after")
    def validate_case_identifiers(self):

        cases = (
            self.sql_cases
            + self.retrieval_cases
            + self.agent_cases
        )

        identifiers = [
            case.case_id
            for case in cases
        ]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError(
                "Benchmark case identifiers must be unique."
            )

        return self

    @property
    def total_cases(self) -> int:

        return (
            len(self.sql_cases)
            + len(self.retrieval_cases)
            + len(self.agent_cases)
        )

    @property
    def dataset_path(self) -> Path:

        return PROJECT_ROOT / self.dataset_file

    @property
    def knowledge_path(self) -> Path:

        return PROJECT_ROOT / self.knowledge_directory


def load_benchmark(
    path: Path = BENCHMARK_PATH,
) -> BenchmarkSuite:
    """Load and validate a versioned benchmark dataset."""

    return BenchmarkSuite.model_validate_json(
        path.read_text(encoding="utf-8")
    )
