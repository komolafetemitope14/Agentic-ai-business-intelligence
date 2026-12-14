from pathlib import Path
from uuid import UUID, uuid4


class StorageError(Exception):
    """Raised when a dataset storage operation fails."""


class DatasetStorageService:
    """Manage uploaded business datasets."""

    def __init__(
        self,
        upload_directory: str | Path | None = None
    ):
        project_root = Path(
            __file__
        ).resolve().parents[3]

        self.upload_directory = (
            Path(upload_directory)
            if upload_directory is not None
            else project_root / "data" / "uploads"
        )

        self.upload_directory.mkdir(
            parents=True,
            exist_ok=True
        )

    def save_dataset(
        self,
        content: bytes
    ) -> tuple[str, Path]:
        """Save a dataset using a unique identifier."""

        dataset_id = str(uuid4())

        file_path = (
            self.upload_directory
            / f"{dataset_id}.csv"
        )

        try:
            with file_path.open("xb") as file:
                try:
                    file.write(content)
                except OSError:
                    file_path.unlink(missing_ok=True)
                    raise

        except OSError as exc:
            raise StorageError(
                "Unable to save dataset."
            ) from exc

        return dataset_id, file_path

    def get_dataset_path(
        self,
        dataset_id: str
    ) -> Path:
        """Retrieve the path of an existing dataset."""

        try:
            validated_id = str(UUID(dataset_id))

        except (ValueError, TypeError) as exc:
            raise StorageError(
                "Invalid dataset identifier."
            ) from exc

        file_path = (
            self.upload_directory
            / f"{validated_id}.csv"
        )

        if not file_path.is_file():
            raise StorageError(
                "Dataset not found."
            )

        return file_path

    def delete_dataset(
        self,
        dataset_id: str
    ) -> None:
        """Delete a stored dataset."""

        file_path = self.get_dataset_path(
            dataset_id
        )

        try:
            file_path.unlink()

        except OSError as exc:
            raise StorageError(
                "Unable to delete dataset."
            ) from exc
