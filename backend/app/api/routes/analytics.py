from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from backend.app.api.routes.datasets import (
    get_storage_service,
    load_stored_dataset,
)
from backend.app.services.analytics import (
    AnalyticsService,
)
from backend.app.services.database import (
    DatabaseError,
    DatabaseService,
)
from backend.app.services.storage import (
    DatasetStorageService,
)
from backend.app.services.validation import (
    DatasetValidationError,
    DatasetValidationService,
)


router = APIRouter(
    prefix="/api/v1/datasets",
    tags=["Business Analytics"]
)


ANALYSIS_CONFIG = {
    "metrics": {
        "required_columns": {
            "order_id",
            "revenue",
            "profit",
            "quantity"
        },
        "numeric_columns": {
            "revenue",
            "profit",
            "quantity"
        }
    },
    "revenue_by_region": {
        "required_columns": {
            "region",
            "revenue"
        },
        "numeric_columns": {
            "revenue"
        }
    },
    "revenue_by_product": {
        "required_columns": {
            "product",
            "revenue"
        },
        "numeric_columns": {
            "revenue"
        }
    }
}


def run_analysis(
    dataset_id: UUID,
    storage: DatasetStorageService,
    analysis_type: str
):
    """Load, validate and analyse a stored dataset."""

    dataframe = load_stored_dataset(
        dataset_id,
        storage
    )

    config = ANALYSIS_CONFIG[analysis_type]

    validator = DatasetValidationService()

    try:
        validated_dataframe = validator.validate(
            dataframe=dataframe,
            required_columns=config["required_columns"],
            numeric_columns=config["numeric_columns"]
        )

    except DatasetValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    try:
        with DatabaseService() as database:
            database.create_table(
                "sales",
                validated_dataframe
            )

            analytics = AnalyticsService(database)

            if analysis_type == "metrics":
                result = analytics.get_sales_summary()

            elif analysis_type == "revenue_by_region":
                result = analytics.get_revenue_by_region()

            elif analysis_type == "revenue_by_product":
                result = analytics.get_revenue_by_product()

            else:
                raise ValueError(
                    "Unsupported analysis type."
                )

    except DatabaseError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to calculate business metrics."
        ) from exc

    return result


@router.get("/{dataset_id}/metrics")
def get_business_metrics(
    dataset_id: UUID,
    storage: DatasetStorageService = Depends(
        get_storage_service
    )
):
    """Return key business performance indicators."""

    return {
        "dataset_id": str(dataset_id),
        "metrics": run_analysis(
            dataset_id,
            storage,
            "metrics"
        )
    }


@router.get("/{dataset_id}/revenue-by-region")
def get_revenue_by_region(
    dataset_id: UUID,
    storage: DatasetStorageService = Depends(
        get_storage_service
    )
):
    """Return revenue grouped by sales region."""

    return {
        "dataset_id": str(dataset_id),
        "revenue_by_region": run_analysis(
            dataset_id,
            storage,
            "revenue_by_region"
        )
    }


@router.get("/{dataset_id}/revenue-by-product")
def get_revenue_by_product(
    dataset_id: UUID,
    storage: DatasetStorageService = Depends(
        get_storage_service
    )
):
    """Return revenue grouped by product."""

    return {
        "dataset_id": str(dataset_id),
        "revenue_by_product": run_analysis(
            dataset_id,
            storage,
            "revenue_by_product"
        )
    }
