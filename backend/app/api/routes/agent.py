from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from starlette.concurrency import run_in_threadpool

from backend.app.api.routes.datasets import (
    get_storage_service,
    load_stored_dataset,
)

from backend.app.schemas.agent_analysis import (
    AgentAnalysisRequest,
    AgentAnalysisResponse,
)

from backend.app.services.agent.planner import (
    AgentPlanningError,
)

from backend.app.services.agent.service import (
    AgentService,
)

from backend.app.services.storage import (
    DatasetStorageService,
)


router = APIRouter(
    prefix="/api/v1/datasets",
    tags=["Agentic Business Intelligence"],
)


@router.post(
    "/{dataset_id}/agent",
    response_model=AgentAnalysisResponse,
)
async def analyze_with_agent(
    dataset_id: UUID,
    request: AgentAnalysisRequest,
    storage: DatasetStorageService = Depends(
        get_storage_service
    ),
):
    """Execute a bounded business intelligence agent workflow."""

    if not request.allow_external_ai:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "external_ai_disabled",
                "message": (
                    "External AI processing consent "
                    "is required for agent planning."
                ),
            },
        )

    dataframe = await run_in_threadpool(
        load_stored_dataset,
        dataset_id,
        storage,
    )

    try:
        service = AgentService()

        return await service.analyze(
            dataset_id=str(dataset_id),
            request=request,
            dataframe=dataframe,
        )

    except AgentPlanningError as error:
        error_mapping = {
            "external_ai_disabled": (
                403,
                "External AI processing is disabled.",
            ),
            "invalid_objective": (
                422,
                "The business objective is invalid.",
            ),
            "schema_unavailable": (
                422,
                "The dataset schema is unavailable.",
            ),
            "prompt_too_large": (
                422,
                "The planning request is too large.",
            ),
        }

        status_code, message = error_mapping.get(
            error.code,
            (
                502,
                "Unable to generate a valid agent plan.",
            ),
        )

        raise HTTPException(
            status_code=status_code,
            detail={
                "code": error.code,
                "message": message,
            },
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "agent_execution_error",
                "message": (
                    "Unable to complete the "
                    "agent workflow."
                ),
            },
        ) from error
