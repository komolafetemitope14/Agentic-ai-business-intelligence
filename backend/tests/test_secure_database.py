import duckdb
import pandas as pd
import pytest

from backend.app.services.secure_database import (
    SecureDatabaseError,
    SecureDatabaseService,
)


@pytest.fixture
def dataframe():
    return pd.DataFrame(
        {
            "product": ["Laptop", "Monitor", "Tablet"],
            "revenue": [1200, 350, 600],
        }
    )


def test_database_initialization(dataframe):
    with SecureDatabaseService(dataframe) as database:
        assert database.list_tables() == ["sales"]


def test_analytical_result(dataframe):
    with SecureDatabaseService(dataframe) as database:
        result = database._connection.execute(
            "SELECT SUM(revenue) FROM sales"
        ).fetchone()

        assert result[0] == 2150


def test_schema_discovery(dataframe):
    with SecureDatabaseService(dataframe) as database:
        schema = database.get_table_schema("sales")

        assert len(schema) == 2

        assert schema[0]["column_name"] == "product"
        assert schema[1]["column_name"] == "revenue"


@pytest.mark.parametrize(
    "setting",
    [
        "enable_external_access",
        "autoinstall_known_extensions",
        "autoload_known_extensions",
        "allow_unsigned_extensions",
        "allow_community_extensions",
        "allow_persistent_secrets",
        "allow_unredacted_secrets",
        "python_enable_replacements",
        "python_scan_all_frames",
    ],
)
def test_security_settings(dataframe, setting):
    with SecureDatabaseService(dataframe) as database:
        value = database._connection.execute(
            "SELECT current_setting(?)",
            [setting],
        ).fetchone()[0]

        assert value is False


def test_configuration_locked(dataframe):
    with SecureDatabaseService(dataframe) as database:
        value = database._connection.execute(
            "SELECT current_setting('lock_configuration')"
        ).fetchone()[0]

        assert value is True


def test_configuration_cannot_be_changed(dataframe):
    with SecureDatabaseService(dataframe) as database:
        with pytest.raises(duckdb.Error):
            database._connection.execute(
                "SET enable_external_access = true"
            )


def test_thread_limit(dataframe):
    with SecureDatabaseService(dataframe) as database:
        value = database._connection.execute(
            "SELECT current_setting('threads')"
        ).fetchone()[0]

        assert value == 2


def test_memory_limit(dataframe):
    with SecureDatabaseService(dataframe) as database:
        value = database._connection.execute(
            "SELECT current_setting('memory_limit')"
        ).fetchone()[0]

        assert value == "244.1 MiB"


def test_temporary_storage_limit(dataframe):
    with SecureDatabaseService(dataframe) as database:
        value = database._connection.execute(
            """
            SELECT current_setting(
                'max_temp_directory_size'
            )
            """
        ).fetchone()[0]

        assert value == "0 bytes"


def test_external_file_access_blocked(
    dataframe,
    tmp_path,
):
    path = tmp_path / "external.csv"
    path.write_text("value\n123\n")

    with SecureDatabaseService(dataframe) as database:
        with pytest.raises(duckdb.Error):
            database._connection.execute(
                "SELECT * FROM read_csv_auto(?)",
                [str(path)],
            ).fetchall()


def test_external_file_write_blocked(
    dataframe,
    tmp_path,
):
    path = tmp_path / "output.csv"

    with SecureDatabaseService(dataframe) as database:
        with pytest.raises(duckdb.Error):
            database._connection.execute(
                "COPY sales TO ? (FORMAT CSV)",
                [str(path)],
            )

    assert not path.exists()


def test_source_dataframe_unregistered(dataframe):
    with SecureDatabaseService(dataframe) as database:
        with pytest.raises(duckdb.Error):
            database._connection.execute(
                "SELECT * FROM _source_dataframe"
            )


def test_python_replacement_scan_blocked(dataframe):
    private_dataframe = pd.DataFrame(
        {"private_value": [123]}
    )

    with SecureDatabaseService(dataframe) as database:
        with pytest.raises(duckdb.Error):
            database._connection.execute(
                "SELECT * FROM private_dataframe"
            )


def test_unauthorized_schema_request(dataframe):
    with SecureDatabaseService(dataframe) as database:
        with pytest.raises(SecureDatabaseError):
            database.get_table_schema("employees")


def test_empty_dataframe():
    with pytest.raises(SecureDatabaseError):
        SecureDatabaseService(pd.DataFrame())


def test_invalid_dataframe():
    with pytest.raises(SecureDatabaseError):
        SecureDatabaseService(None)


def test_database_isolation(dataframe):
    other = pd.DataFrame(
        {"revenue": [500]}
    )

    with SecureDatabaseService(dataframe) as first:
        with SecureDatabaseService(other) as second:

            first_total = first._connection.execute(
                "SELECT SUM(revenue) FROM sales"
            ).fetchone()[0]

            second_total = second._connection.execute(
                "SELECT SUM(revenue) FROM sales"
            ).fetchone()[0]

            assert first_total == 2150
            assert second_total == 500


def test_context_manager_closes_connection(dataframe):
    with SecureDatabaseService(dataframe) as database:
        assert database._connection is not None

    assert database._connection is None


def test_repeated_close_is_safe(dataframe):
    database = SecureDatabaseService(dataframe)

    database.close()
    database.close()

    assert database._connection is None
