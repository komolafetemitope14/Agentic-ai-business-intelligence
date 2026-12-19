"""Dataset storage and authenticated ownership isolation."""

import hashlib
import json

from pathlib import Path
from uuid import UUID, uuid4


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_UPLOAD_DIRECTORY = (
    PROJECT_ROOT / "data" / "uploads"
)


class StorageError(Exception):
    """Raised when a dataset storage operation fails."""


class DatasetStorageService:
    """Manage uploaded business datasets."""

    def __init__(
        self,
        upload_directory: str | Path | None = None,
    ):
        self.upload_directory = (
            Path(upload_directory)
            if upload_directory is not None
            else DEFAULT_UPLOAD_DIRECTORY
        )

        self.upload_directory.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

    @classmethod
    def for_owner(
        cls,
        issuer: str,
        subject: str,
        upload_directory: str | Path | None = None,
    ) -> "DatasetStorageService":
        """Construct storage scoped to a verified identity."""

        if (
            not isinstance(issuer, str)
            or not isinstance(subject, str)
            or not issuer.strip()
            or not subject.strip()
            or len(subject) > 255
        ):
            raise StorageError(
                "Invalid dataset owner identity."
            )

        identity = json.dumps(
            [issuer, subject],
            ensure_ascii=True,
            separators=(",", ":"),
        )

        owner_identifier = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        root = (
            Path(upload_directory)
            if upload_directory is not None
            else DEFAULT_UPLOAD_DIRECTORY
        )

        owners_directory = root / "owners"

        owner_directory = (
            owners_directory / owner_identifier
        )

        if (
            owners_directory.is_symlink()
            or owner_directory.is_symlink()
        ):
            raise StorageError(
                "Invalid dataset storage namespace."
            )

        return cls(
            upload_directory=owner_directory
        )

    def save_dataset(
        self,
        content: bytes,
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
                    file_path.unlink(
                        missing_ok=True
                    )
                    raise

        except OSError as exc:
            raise StorageError(
                "Unable to save dataset."
            ) from exc

        return dataset_id, file_path

    def get_dataset_path(
        self,
        dataset_id: str,
    ) -> Path:
        """Retrieve a dataset inside the current namespace."""

        try:
            validated_id = str(
                UUID(dataset_id)
            )

        except (ValueError, TypeError) as exc:
            raise StorageError(
                "Invalid dataset identifier."
            ) from exc

        file_path = (
            self.upload_directory
            / f"{validated_id}.csv"
        )

        if (
            file_path.is_symlink()
            or not file_path.is_file()
        ):
            raise StorageError(
                "Dataset not found."
            )

        return file_path

    def delete_dataset(
        self,
        dataset_id: str,
    ) -> None:
        """Delete a dataset inside the current namespace."""

        file_path = self.get_dataset_path(
            dataset_id
        )

        try:
            file_path.unlink()

        except OSError as exc:
            raise StorageError(
                "Unable to delete dataset."
            ) from exc
