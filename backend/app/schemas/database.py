from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ColumnSchema(BaseModel):
    """Represent the metadata of a database column."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True
    )

    column_name: str = Field(
        min_length=1
    )

    data_type: str = Field(
        min_length=1
    )

    @field_validator("column_name", "data_type")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError(
                "Schema values cannot be blank."
            )

        return value


class TableSchema(BaseModel):
    """Represent a database table and its columns."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True
    )

    table_name: str = Field(
        min_length=1
    )

    columns: tuple[ColumnSchema, ...] = Field(
        min_length=1
    )

    @field_validator("table_name")
    @classmethod
    def validate_table_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError(
                "Table name cannot be blank."
            )

        return value

    @model_validator(mode="after")
    def validate_unique_columns(self):
        column_names = [
            column.column_name.casefold()
            for column in self.columns
        ]

        if len(column_names) != len(set(column_names)):
            raise ValueError(
                "Column names must be unique within a table."
            )

        return self


class DatabaseSchema(BaseModel):
    """Represent the discovered structure of a database."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True
    )

    dialect: Literal["duckdb"] = "duckdb"

    tables: tuple[TableSchema, ...] = ()

    @model_validator(mode="after")
    def validate_unique_tables(self):
        table_names = [
            table.table_name.casefold()
            for table in self.tables
        ]

        if len(table_names) != len(set(table_names)):
            raise ValueError(
                "Table names must be unique within a database."
            )

        return self
