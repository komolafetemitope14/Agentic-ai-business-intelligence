import numpy as np
import pandas as pd


class DatasetValidationError(Exception):
    """Raised when a dataset cannot support an analysis."""


class DatasetValidationService:
    """Validate datasets before analytical operations."""

    def validate(
        self,
        dataframe: pd.DataFrame,
        required_columns: set[str],
        numeric_columns: set[str]
    ) -> pd.DataFrame:
        """Validate required columns and numeric values."""

        missing_columns = sorted(
            required_columns - set(dataframe.columns)
        )

        if missing_columns:
            raise DatasetValidationError(
                "Missing required columns: "
                + ", ".join(missing_columns)
            )

        validated = dataframe.copy()

        for column in sorted(required_columns):
            if validated[column].isna().any():
                raise DatasetValidationError(
                    f"Column '{column}' contains missing values."
                )

        for column in sorted(numeric_columns):
            try:
                converted = pd.to_numeric(
                    validated[column],
                    errors="raise"
                )

            except (ValueError, TypeError) as exc:
                raise DatasetValidationError(
                    f"Column '{column}' must contain numeric values."
                ) from exc

            if not np.isfinite(
                converted.to_numpy(dtype=float)
            ).all():
                raise DatasetValidationError(
                    f"Column '{column}' contains non-finite values."
                )

            validated[column] = converted

        return validated
