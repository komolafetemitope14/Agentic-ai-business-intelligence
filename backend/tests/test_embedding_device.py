from unittest.mock import patch

import pytest

from backend.app.services.rag.device import (
    EmbeddingDeviceError,
    resolve_embedding_device,
)


def test_automatic_cpu_selection():
    with patch(
        "torch.cuda.is_available",
        return_value=False,
    ):
        result = resolve_embedding_device("auto")

        assert result.selected_device == "cpu"


def test_explicit_cpu_selection():
    result = resolve_embedding_device("cpu")

    assert result.selected_device == "cpu"


def test_unavailable_cuda_rejected():
    with patch(
        "torch.cuda.is_available",
        return_value=False,
    ):
        with pytest.raises(EmbeddingDeviceError):
            resolve_embedding_device("cuda")


def test_automatic_cuda_selection():
    with (
        patch(
            "torch.cuda.is_available",
            return_value=True,
        ),
        patch(
            "torch.cuda.device_count",
            return_value=1,
        ),
        patch(
            "torch.cuda.get_device_name",
            return_value="Test NVIDIA GPU",
        ),
    ):
        result = resolve_embedding_device("auto")

        assert result.selected_device == "cuda"
        assert result.cuda_available is True
        assert result.cuda_device_count == 1
