import duckdb
import pandas as pd
import pytest

from pydantic import ValidationError

from backend.evaluation.benchmark import (
    BenchmarkSuite,
    load_benchmark,
)

from backend.app.services.agent.analytics_tools import (
    build_agent_registry,
)


REFERENCE_QUERIES = {
    "sql-001": """
        SELECT
            SUM(revenue) AS total_revenue
        FROM sales
    """,

    "sql-002": """
        SELECT
            SUM(profit) AS total_profit
        FROM sales
    """,

    "sql-003": """
        SELECT
            COUNT(DISTINCT order_id) AS total_orders
        FROM sales
    """,

    "sql-004": """
        SELECT
            SUM(quantity) AS total_units_sold
        FROM sales
    """,

    "sql-005": """
        SELECT
            SUM(revenue)
            / NULLIF(COUNT(DISTINCT order_id), 0)
            AS average_order_value
        FROM sales
    """,

    "sql-006": """
        SELECT
            ROUND(
                100.0 * SUM(profit)
                / NULLIF(SUM(revenue), 0),
                2
            ) AS profit_margin
        FROM sales
    """,

    "sql-007": """
        SELECT
            region,
            SUM(revenue) AS total_revenue
        FROM sales
        GROUP BY region
        ORDER BY total_revenue DESC, region ASC
    """,

    "sql-008": """
        SELECT
            product,
            SUM(revenue) AS total_revenue
        FROM sales
        GROUP BY product
        ORDER BY total_revenue DESC, product ASC
    """,
}


@pytest.fixture(scope="module")
def benchmark():

    return load_benchmark()


@pytest.fixture(scope="module")
def dataframe(benchmark):

    return pd.read_csv(
        benchmark.dataset_path
    )


def test_benchmark_version(benchmark):

    assert benchmark.version == "1.0.0"


def test_benchmark_case_counts(benchmark):

    assert len(benchmark.sql_cases) == 8

    assert len(benchmark.retrieval_cases) == 11

    assert len(benchmark.agent_cases) == 3

    assert benchmark.total_cases == 22


def test_sample_dataset_exists(
    benchmark,
    dataframe,
):

    assert benchmark.dataset_path.is_file()

    assert len(dataframe) == 20

    assert len(dataframe.columns) == 10


def test_knowledge_documents_exist(benchmark):

    assert benchmark.knowledge_path.is_dir()

    for case in benchmark.retrieval_cases:

        for filename in case.expected_filenames:

            assert (
                benchmark.knowledge_path / filename
            ).is_file()


def test_reference_query_coverage(benchmark):

    identifiers = {
        case.case_id
        for case in benchmark.sql_cases
    }

    assert identifiers == set(REFERENCE_QUERIES)


@pytest.mark.parametrize(
    "case_id",
    list(REFERENCE_QUERIES),
)
def test_sql_reference_results(
    case_id,
    benchmark,
    dataframe,
):

    case = next(
        case
        for case in benchmark.sql_cases
        if case.case_id == case_id
    )

    with duckdb.connect(
        database=":memory:"
    ) as connection:

        connection.register(
            "sales",
            dataframe,
        )

        result = connection.execute(
            REFERENCE_QUERIES[case_id]
        )

        columns = [
            column[0]
            for column in result.description
        ]

        rows = [
            list(row)
            for row in result.fetchall()
        ]

    assert columns == case.expected_columns

    assert rows == case.expected_rows


def test_agent_tools_exist(
    benchmark,
    dataframe,
):

    registry = build_agent_registry(
        dataset_id="evaluation-sample",
        dataframe=dataframe,
    )

    registered_tools = {
        tool.name
        for tool in registry.list_tools()
    }

    for case in benchmark.agent_cases:

        assert set(
            case.required_tools
        ).issubset(registered_tools)

        assert set(
            case.allowed_tools
        ).issubset(registered_tools)


def test_duplicate_case_identifiers_rejected(
    benchmark,
):

    payload = benchmark.model_dump()

    duplicate = dict(
        payload["sql_cases"][0]
    )

    payload["sql_cases"].append(
        duplicate
    )

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )


def test_invalid_row_width_rejected(
    benchmark,
):

    payload = benchmark.model_dump()

    payload["sql_cases"][0][
        "expected_rows"
    ] = [[33820, 9000]]

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )


def test_invalid_agent_tool_requirements(
    benchmark,
):

    payload = benchmark.model_dump()

    payload["agent_cases"][0][
        "required_tools"
    ].append(
        "unregistered_tool"
    )

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )


def test_abstention_cannot_require_documents(
    benchmark,
):

    payload = benchmark.model_dump()

    case = payload["retrieval_cases"][-1]

    case["expected_filenames"] = [
        "business_metrics.md"
    ]

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )


def test_retrieval_requires_expected_documents(
    benchmark,
):

    payload = benchmark.model_dump()

    payload["retrieval_cases"][0][
        "expected_filenames"
    ] = []

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )


def test_invalid_source_filename_rejected(
    benchmark,
):

    payload = benchmark.model_dump()

    payload["retrieval_cases"][0][
        "expected_filenames"
    ] = ["../private.txt"]

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )


def test_unknown_benchmark_fields_rejected(
    benchmark,
):

    payload = benchmark.model_dump()

    payload["unexpected_field"] = True

    with pytest.raises(ValidationError):

        BenchmarkSuite.model_validate(
            payload
        )
