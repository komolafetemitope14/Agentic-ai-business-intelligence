from dataclasses import dataclass
from typing import Literal

import torch


DevicePreference = Literal[
    "auto",
    "cpu",
    "cuda",
]


class EmbeddingDeviceError(Exception):
    """Raised when an embedding device is unavailable."""


@dataclass(frozen=True)
class DeviceInformation:
    requested_device: str
    selected_device: str
    cuda_available: bool
    cuda_device_count: int
    cuda_version: str | None
    device_name: str
    torch_version: str


def resolve_embedding_device(
    preference: DevicePreference = "auto",
) -> DeviceInformation:
    if preference not in {
        "auto",
        "cpu",
        "cuda",
    }:
        raise EmbeddingDeviceError(
            "Unsupported embedding device."
        )

    cuda_available = torch.cuda.is_available()

    cuda_device_count = (
        torch.cuda.device_count()
        if cuda_available
        else 0
    )

    if preference == "cuda":
        if (
            not cuda_available
            or cuda_device_count < 1
        ):
            raise EmbeddingDeviceError(
                "CUDA was requested but no compatible "
                "CUDA device is available."
            )

        selected_device = "cuda"

    elif preference == "auto":
        selected_device = (
            "cuda"
            if cuda_available
            and cuda_device_count > 0
            else "cpu"
        )

    else:
        selected_device = "cpu"

    try:
        device_name = (
            torch.cuda.get_device_name(0)
            if selected_device == "cuda"
            else "CPU"
        )

    except RuntimeError as error:
        raise EmbeddingDeviceError(
            "Unable to initialize the selected device."
        ) from error

    return DeviceInformation(
        requested_device=preference,
        selected_device=selected_device,
        cuda_available=cuda_available,
        cuda_device_count=cuda_device_count,
        cuda_version=torch.version.cuda,
        device_name=device_name,
        torch_version=str(torch.__version__),
    )
