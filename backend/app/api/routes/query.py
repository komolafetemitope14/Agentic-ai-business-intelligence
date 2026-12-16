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
from backend.app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResponse,
)
from backend.app.schemas.sql_execution import (
    SQLExecutionErrorCode,
)
from backend.app.services.analysis import (
    AnalysisPreparationError,
    AnalysisService,
)
from backend.app.services.llm.base import (
    LLMError,
)
from backend.app.services.llm.factory import (
    create_llm_provider,
)
from backend.app.services.sql_execution import (
    SQLExecutionError,
)
from backend.app.services.sql_generation_errors import (
    SQLGenerationError,
    SQLGenerationErrorCode,
    SQLGenerationErrorHandler,
)
from backend.app.services.storage import (
    DatasetStorageService,
)


router = APIRouter(
    prefix="/api/v1/datasets",
    tags=["AI Business Analysis"],
)


GENERATION_ERROR_STATUS = {
    SQLGenerationErrorCode.INVALID_QUESTION: 422,
    SQLGenerationErrorCode.PROMPT_PREPARATION_FAILED: 422,
    SQLGenerationErrorCode.PROVIDER_CONFIGURATION_ERROR: 503,
    SQLGenerationErrorCode.PROVIDER_RATE_LIMIT: 429,
    SQLGenerationErrorCode.PROVIDER_TIMEOUT: 504,
    SQLGenerationErrorCode.PROVIDER_REQUEST_FAILED: 502,
    SQLGenerationErrorCode.INVALID_PROVIDER_RESPONSE: 502,
    SQLGenerationErrorCode.INVALID_GENERATED_RESPONSE: 502,
    SQLGenerationErrorCode.PROVIDER_ERROR: 502,
}


EXECUTION_ERROR_STATUS = {
    SQLExecutionErrorCode.VALIDATION_REJECTED: 422,
    SQLExecutionErrorCode.DATABASE_INITIALIZATION_FAILED: 500,
    SQLExecutionErrorCode.QUERY_TIMEOUT: 504,
    SQLExecutionErrorCode.QUERY_EXECUTION_FAILED: 422,
    SQLExecutionErrorCode.RESULT_SERIALIZATION_FAILED: 500,
    SQLExecutionErrorCode.RESULT_SIZE_EXCEEDED: 422,
}


def generation_http_error(
    error: SQLGenerationError,
) -> HTTPException:

    return HTTPException(
        status_code=GENERATION_ERROR_STATUS.get(
            error.code,
            502,
        ),
        detail=error.to_dict(),
    )


@router.post(
    "/{dataset_id}/query",
    response_model=AnalysisResponse,
)
def query_dataset(
    dataset_id: UUID,
    request: AnalysisRequest,
    storage: DatasetStorageService = Depends(
        get_storage_service
    ),
) -> AnalysisResponse:
    """Analyze an uploaded dataset using natural language."""

    dataframe = load_stored_dataset(
        dataset_id,
        storage,
    )

    try:

        with create_llm_provider() as provider:

            service = AnalysisService(provider)

            return service.analyze(
                dataset_id=str(dataset_id),
                request=request,
                dataframe=dataframe,
            )

    except AnalysisPreparationError:

        raise HTTPException(
            status_code=422,
            detail={
                "code": "dataset_preparation_failed",
                "message": (
                    "Unable to prepare the dataset "
                    "for AI analysis."
                ),
            },
        ) from None

    except SQLGenerationError as error:

        raise generation_http_error(
            error
        ) from None

    except SQLExecutionError as error:

        raise HTTPException(
            status_code=EXECUTION_ERROR_STATUS.get(
                error.code,
                500,
            ),
            detail=error.to_dict(),
        ) from None

    except LLMError as error:

        classified = (
            SQLGenerationErrorHandler.classify(
                error
            )
        )

        raise generation_http_error(
            classified
        ) from None

    except Exception:

        raise HTTPException(
            status_code=500,
            detail={
                "code": "analysis_failed",
                "message": (
                    "Unable to complete the analysis."
                ),
            },
        ) from None
