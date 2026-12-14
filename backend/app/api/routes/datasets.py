import json
from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)

from backend.app.services.ingestion import (
    DataIngestionError,
    DataIngestionService,
)
from backend.app.services.storage import (
    DatasetStorageService,
    StorageError,
)


router = APIRouter(
    prefix="/api/v1/datasets",
    tags=["Datasets"]
)

MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_PREVIEW_LIMIT = 100


def get_storage_service() -> DatasetStorageService:
    """Provide a dataset storage service."""

    try:
        return DatasetStorageService()

    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to initialize dataset storage."
        ) from exc


def load_stored_dataset(
    dataset_id: UUID,
    storage: DatasetStorageService
):
    """Load an existing dataset using its identifier."""

    try:
        file_path = storage.get_dataset_path(
            str(dataset_id)
        )

    except StorageError as exc:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found."
        ) from exc

    ingestion = DataIngestionService()

    try:
        dataframe = ingestion.load_csv(
            file_path
        )

    except DataIngestionError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to read stored dataset."
        ) from exc

    return dataframe


@router.post(
    "/upload",
    status_code=status.HTTP_201_CREATED
)
def upload_dataset(
    file: UploadFile = File(...),
    storage: DatasetStorageService = Depends(
        get_storage_service
    )
):
    """Upload and validate a CSV business dataset."""

    filename = file.filename or ""

    try:
        if Path(filename).suffix.lower() != ".csv":
            raise HTTPException(
                status_code=415,
                detail="Only CSV files are supported."
            )

        content = file.file.read(
            MAX_FILE_SIZE + 1
        )

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 5 MiB limit."
            )

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        ingestion = DataIngestionService()

        dataset_id, file_path = (
            storage.save_dataset(content)
        )

        try:
            dataframe = ingestion.load_csv(
                file_path
            )

            summary = ingestion.get_dataset_summary(
                dataframe
            )

        except DataIngestionError as exc:
            storage.delete_dataset(dataset_id)

            raise HTTPException(
                status_code=400,
                detail=str(exc)
            ) from exc

        return {
            "message": "Dataset uploaded successfully.",
            "dataset_id": dataset_id,
            "filename": filename,
            "file_size_bytes": len(content),
            "summary": summary
        }

    except (StorageError, OSError) as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to process dataset storage."
        ) from exc

    finally:
        file.file.close()


@router.get("/{dataset_id}")
def get_dataset(
    dataset_id: UUID,
    storage: DatasetStorageService = Depends(
        get_storage_service
    )
):
    """Retrieve metadata for an uploaded dataset."""

    dataframe = load_stored_dataset(
        dataset_id,
        storage
    )

    ingestion = DataIngestionService()

    return {
        "dataset_id": str(dataset_id),
        "summary": ingestion.get_dataset_summary(
            dataframe
        )
    }


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: UUID,
    limit: int = Query(
        default=10,
        ge=1,
        le=MAX_PREVIEW_LIMIT
    ),
    offset: int = Query(
        default=0,
        ge=0
    ),
    storage: DatasetStorageService = Depends(
        get_storage_service
    )
):
    """Return a paginated preview of dataset records."""

    dataframe = load_stored_dataset(
        dataset_id,
        storage
    )

    total_rows = len(dataframe)

    preview = dataframe.iloc[
        offset:offset + limit
    ]

    records = json.loads(
        preview.to_json(
            orient="records",
            date_format="iso"
        )
    )

    return {
        "dataset_id": str(dataset_id),
        "total_rows": total_rows,
        "limit": limit,
        "offset": offset,
        "returned_rows": len(records),
        "has_more": (
            offset + len(records) < total_rows
        ),
        "columns": dataframe.columns.tolist(),
        "records": records
    }
