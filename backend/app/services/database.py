import re

import duckdb
import pandas as pd


class DatabaseError(Exception):
    """Raised when a database operation fails."""


class DatabaseService:
    """Manage DuckDB connections and analytical database operations."""

    def __init__(self, database_path: str = ":memory:"):
        self.connection = duckdb.connect(
            database=database_path
        )

    @staticmethod
    def _validate_table_name(table_name: str) -> None:
        """Validate table names before using them in SQL."""

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*",
            table_name
        ):
            raise DatabaseError(
                "Invalid table name."
            )

    def create_table(
        self,
        table_name: str,
        dataframe: pd.DataFrame
    ) -> None:
        """Create or replace a table from a Pandas DataFrame."""

        self._validate_table_name(table_name)

        try:
            self.connection.register(
                "_source_dataframe",
                dataframe
            )

            try:
                self.connection.execute(
                    f'''
                    CREATE OR REPLACE TABLE "{table_name}" AS
                    SELECT * FROM _source_dataframe
                    '''
                )

            finally:
                self.connection.unregister(
                    "_source_dataframe"
                )

        except duckdb.Error as exc:
            raise DatabaseError(
                "Unable to create database table."
            ) from exc

    def list_tables(self) -> list[str]:
        """Return the names of available database tables."""

        try:
            rows = self.connection.execute(
                "SHOW TABLES"
            ).fetchall()

            return [row[0] for row in rows]

        except duckdb.Error as exc:
            raise DatabaseError(
                "Unable to list database tables."
            ) from exc

    def get_table_schema(
        self,
        table_name: str
    ) -> list[dict]:
        """Return column names and database data types."""

        self._validate_table_name(table_name)

        try:
            rows = self.connection.execute(
                f'DESCRIBE "{table_name}"'
            ).fetchall()

            return [
                {
                    "column_name": row[0],
                    "data_type": row[1]
                }
                for row in rows
            ]

        except duckdb.Error as exc:
            raise DatabaseError(
                "Unable to retrieve table schema."
            ) from exc

    def execute_query(
        self,
        query: str
    ) -> pd.DataFrame:
        """Execute trusted internal SQL and return the results."""

        try:
            return self.connection.execute(
                query
            ).fetchdf()

        except duckdb.Error as exc:
            raise DatabaseError(
                "Unable to execute SQL query."
            ) from exc

    def close(self) -> None:
        """Close the database connection."""

        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
