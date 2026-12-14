import numpy as np
import pandas as pd
import pytest

from backend.app.services.validation import (
    DatasetValidationError,
    DatasetValidationService,
)


@pytest.fixture
def validator():
    return DatasetValidationService()


def test_valid_dataset(validator):
    dataframe = pd.DataFrame({
        "product": ["Laptop", "Monitor"],
        "revenue": [1200, 350]
    })

    result = validator.validate(
        dataframe=dataframe,
        required_columns={"product", "revenue"},
        numeric_columns={"revenue"}
    )

    pd.testing.assert_frame_equal(
        result,
        dataframe
    )

    assert result is not dataframe


def test_numeric_string_conversion(validator):
    dataframe = pd.DataFrame({
        "revenue": ["1200", "350"]
    })

    result = validator.validate(
        dataframe=dataframe,
        required_columns={"revenue"},
        numeric_columns={"revenue"}
    )

    assert result["revenue"].tolist() == [
        1200,
        350
    ]

    assert pd.api.types.is_numeric_dtype(
        result["revenue"]
    )

    assert dataframe["revenue"].tolist() == [
        "1200",
        "350"
    ]


def test_missing_required_columns(validator):
    dataframe = pd.DataFrame({
        "product": ["Laptop"]
    })

    with pytest.raises(
        DatasetValidationError,
        match="Missing required columns: profit, revenue"
    ):
        validator.validate(
            dataframe=dataframe,
            required_columns={
                "product",
                "revenue",
                "profit"
            },
            numeric_columns={
                "revenue",
                "profit"
            }
        )


def test_missing_required_values(validator):
    dataframe = pd.DataFrame({
        "revenue": [1200, None]
    })

    with pytest.raises(
        DatasetValidationError,
        match="Column 'revenue' contains missing values."
    ):
        validator.validate(
            dataframe=dataframe,
            required_columns={"revenue"},
            numeric_columns={"revenue"}
        )


def test_invalid_numeric_values(validator):
    dataframe = pd.DataFrame({
        "revenue": [1200, "invalid"]
    })

    with pytest.raises(
        DatasetValidationError,
        match="Column 'revenue' must contain numeric values."
    ):
        validator.validate(
            dataframe=dataframe,
            required_columns={"revenue"},
            numeric_columns={"revenue"}
        )


@pytest.mark.parametrize(
    "value",
    [np.inf, -np.inf],
    ids=[
        "positive-infinity",
        "negative-infinity"
    ]
)
def test_non_finite_numeric_values(
    validator,
    value
):
    dataframe = pd.DataFrame({
        "revenue": [1200, value]
    })

    with pytest.raises(
        DatasetValidationError,
        match="Column 'revenue' contains non-finite values."
    ):
        validator.validate(
            dataframe=dataframe,
            required_columns={"revenue"},
            numeric_columns={"revenue"}
        )


def test_missing_values_in_optional_columns(
    validator
):
    dataframe = pd.DataFrame({
        "product": ["Laptop", "Monitor"],
        "revenue": [1200, 350],
        "description": [None, None]
    })

    result = validator.validate(
        dataframe=dataframe,
        required_columns={
            "product",
            "revenue"
        },
        numeric_columns={"revenue"}
    )

    assert len(result) == 2

    assert result["description"].isna().all()
