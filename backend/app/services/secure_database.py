import duckdb
import pandas as pd


class SecureDatabaseError(Exception):
    """Represent restricted database initialization failures."""


class SecureDatabaseService:
    """Provide an isolated analytical database per request."""

    CONFIG = {
        "enable_external_access": "false",
        "autoinstall_known_extensions": "false",
        "autoload_known_extensions": "false",
        "allow_unsigned_extensions": "false",
        "allow_community_extensions": "false",
        "allow_persistent_secrets": "false",
        "allow_unredacted_secrets": "false",
        "python_enable_replacements": "false",
        "python_scan_all_frames": "false",
        "memory_limit": "256MB",
        "threads": "2",
        "max_temp_directory_size": "0B",
    }

    def __init__(self, dataframe: pd.DataFrame) -> None:
        self._connection = None

        if not isinstance(dataframe, pd.DataFrame):
            raise SecureDatabaseError(
                "A valid DataFrame is required."
            )

        if dataframe.empty:
            raise SecureDatabaseError(
                "The dataset contains no records."
            )

        try:
            self._connection = duckdb.connect(
                database=":memory:",
                config=self.CONFIG.copy(),
            )

            self._initialize_dataset(dataframe)
            self._lock_configuration()
            self._verify_security()

        except Exception:
            self.close()

            raise SecureDatabaseError(
                "Unable to initialize restricted database."
            ) from None

    def _initialize_dataset(
        self,
        dataframe: pd.DataFrame,
    ) -> None:
        self._connection.register(
            "_source_dataframe",
            dataframe,
        )

        try:
            self._connection.execute(
                """
                CREATE TABLE sales AS
                SELECT * FROM _source_dataframe
                """
            )

        finally:
            self._connection.unregister(
                "_source_dataframe"
            )

    def _lock_configuration(self) -> None:
        self._connection.execute(
            "SET lock_configuration = true"
        )

    def _verify_security(self) -> None:
        for name, expected in self.CONFIG.items():

            actual = self._connection.execute(
                "SELECT current_setting(?)",
                [name],
            ).fetchone()[0]

            if expected == "false" and actual is not False:
                raise SecureDatabaseError(
                    "A required security setting is disabled."
                )

        locked = self._connection.execute(
            "SELECT current_setting('lock_configuration')"
        ).fetchone()[0]

        if locked is not True:
            raise SecureDatabaseError(
                "Database configuration is not locked."
            )

        threads = self._connection.execute(
            "SELECT current_setting('threads')"
        ).fetchone()[0]

        if threads != 2:
            raise SecureDatabaseError(
                "Unexpected database thread configuration."
            )

    def get_table_schema(
        self,
        table_name: str,
    ) -> list[dict[str, str]]:

        if table_name != "sales":
            raise SecureDatabaseError(
                "Unauthorized table name."
            )

        try:
            rows = self._connection.execute(
                'DESCRIBE "sales"'
            ).fetchall()

            return [
                {
                    "column_name": row[0],
                    "data_type": row[1],
                }
                for row in rows
            ]

        except Exception:
            raise SecureDatabaseError(
                "Unable to retrieve dataset schema."
            ) from None

    def list_tables(self) -> list[str]:
        try:
            rows = self._connection.execute(
                "SHOW TABLES"
            ).fetchall()

            return [row[0] for row in rows]

        except Exception:
            raise SecureDatabaseError(
                "Unable to retrieve database tables."
            ) from None

    def close(self) -> None:
        if self._connection is not None:
            connection = self._connection
            self._connection = None
            connection.close()

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> None:
        self.close()
