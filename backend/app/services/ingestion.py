from pathlib import Path

import pandas as pd


class DataIngestionError(Exception):
    """Raised when a dataset cannot be loaded or validated."""


class DataIngestionService:
    """Service responsible for loading and inspecting business datasets."""

    def load_csv(self, file_path: str | Path) -> pd.DataFrame:
        """Load a CSV file into a Pandas DataFrame."""

        path = Path(file_path)

        if not path.exists():
            raise DataIngestionError(
                f"Dataset not found: {path.name}"
            )

        if not path.is_file():
            raise DataIngestionError(
                "The provided path is not a file."
            )

        if path.suffix.lower() != ".csv":
            raise DataIngestionError(
                "Only CSV files are supported."
            )

        try:
            dataframe = pd.read_csv(path)

        except pd.errors.EmptyDataError as exc:
            raise DataIngestionError(
                "The CSV file is empty."
            ) from exc

        except pd.errors.ParserError as exc:
            raise DataIngestionError(
                "The CSV file contains invalid formatting."
            ) from exc

        except (OSError, UnicodeError) as exc:
            raise DataIngestionError(
                "Unable to read the CSV file."
            ) from exc

        if dataframe.empty:
            raise DataIngestionError(
                "The dataset contains no records."
            )

        return dataframe

    def get_dataset_summary(
        self,
        dataframe: pd.DataFrame
    ) -> dict:
        """Return metadata describing a dataset."""

        return {
            "row_count": int(dataframe.shape[0]),
            "column_count": int(dataframe.shape[1]),
            "columns": dataframe.columns.tolist(),
            "data_types": {
                column: str(dtype)
                for column, dtype in dataframe.dtypes.items()
            },
            "missing_values": {
                column: int(count)
                for column, count in dataframe.isnull().sum().items()
            }
        }
