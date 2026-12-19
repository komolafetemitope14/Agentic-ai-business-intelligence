"""Tests for API resource protection and sanitized logging."""

import json
import logging

from uuid import UUID

import pytest

from fastapi import FastAPI, File, UploadFile
from fastapi.testclient import TestClient

from backend.app.core.request_protection import (
    RequestProtectionSettings,
    SlidingWindowLimiter,
    classify_request,
    configure_request_protection,
)

from backend.app.main import create_app


BASE = "/api/v1/datasets"


def make_client(**overrides):

    options = {
        "rate_limit_enabled": True,
        "general_requests_per_minute": 120,
        "ai_requests_per_minute": 10,
        "max_json_body_bytes": 128,
        "max_upload_body_bytes": 1024,
        "log_requests": True,
    }

    options.update(overrides)

    settings = RequestProtectionSettings(**options)

    app = FastAPI()

    configure_request_protection(app, settings)

    @app.get("/health")
    def health():
        return {"status": "healthy"}

    @app.get(BASE + "/{dataset_id}")
    def dataset(dataset_id: str):
        return {"dataset_id": dataset_id}

    @app.post(BASE + "/{dataset_id}/query")
    def query(dataset_id: str, payload: dict):
        return payload

    @app.post(BASE + "/{dataset_id}/agent")
    def agent(dataset_id: str, payload: dict):
        return payload

    @app.post(BASE + "/upload")
    async def upload(file: UploadFile = File(...)):
        content = await file.read()
        return {
            "filename": file.filename,
            "size": len(content),
        }

    return TestClient(app)


def test_sliding_window_accepts_requests():
    limiter = SlidingWindowLimiter()

    assert limiter.acquire("general", 2, now=0) == (True, 0)
    assert limiter.acquire("general", 2, now=1) == (True, 0)


def test_sliding_window_rejects_excess_requests():
    limiter = SlidingWindowLimiter()

    limiter.acquire("general", 1, now=0)

    allowed, retry_after = limiter.acquire(
        "general",
        1,
        now=10,
    )

    assert allowed is False
    assert retry_after == 50


def test_sliding_window_expires_old_requests():
    limiter = SlidingWindowLimiter()

    limiter.acquire("general", 1, now=0)

    assert limiter.acquire(
        "general",
        1,
        now=60,
    ) == (True, 0)


def test_general_rate_limit():
    client = make_client(
        general_requests_per_minute=2,
    )

    assert client.get(BASE + "/example").status_code == 200
    assert client.get(BASE + "/example").status_code == 200

    response = client.get(BASE + "/example")

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) >= 1


def test_ai_requests_share_rate_limit():
    client = make_client(
        ai_requests_per_minute=1,
    )

    first = client.post(
        BASE + "/example/query",
        json={"question": "Revenue?"},
    )

    second = client.post(
        BASE + "/example/agent",
        json={"objective": "Business report"},
    )

    assert first.status_code == 200
    assert second.status_code == 429

    assert client.get(BASE + "/example").status_code == 200


def test_health_excluded_from_rate_limit():
    client = make_client(
        general_requests_per_minute=1,
    )

    assert client.get(BASE + "/example").status_code == 200
    assert client.get(BASE + "/example").status_code == 429

    for _ in range(5):
        assert client.get("/health").status_code == 200


def test_rate_limit_can_be_disabled():
    client = make_client(
        rate_limit_enabled=False,
        general_requests_per_minute=1,
    )

    for _ in range(5):
        assert client.get(BASE + "/example").status_code == 200


def test_oversized_json_body():
    client = make_client(
        max_json_body_bytes=32,
    )

    response = client.post(
        BASE + "/example/query",
        json={"question": "x" * 100},
    )

    assert response.status_code == 413


def test_oversized_upload_body():
    client = make_client(
        max_upload_body_bytes=256,
    )

    response = client.post(
        BASE + "/upload",
        files={
            "file": (
                "large.csv",
                b"x" * 1024,
                "text/csv",
            ),
        },
    )

    assert response.status_code == 413


def test_oversized_streamed_body():
    client = make_client(
        max_json_body_bytes=32,
    )

    response = client.post(
        BASE + "/example/query",
        content=iter([
            b"x" * 20,
            b"x" * 20,
        ]),
        headers={
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 413


def test_valid_json_body_is_preserved():
    client = make_client()

    payload = {
        "question": "What is total revenue?",
        "use_knowledge": False,
    }

    response = client.post(
        BASE + "/example/query",
        json=payload,
    )

    assert response.status_code == 200
    assert response.json() == payload


def test_valid_upload_body_is_preserved():
    client = make_client()

    content = b"product,revenue\nLaptop,1200\n"

    response = client.post(
        BASE + "/upload",
        files={
            "file": (
                "sales.csv",
                content,
                "text/csv",
            ),
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "filename": "sales.csv",
        "size": len(content),
    }


def test_request_id_generated():
    client = make_client()

    response = client.get("/health")

    request_id = response.headers["x-request-id"]

    assert UUID(request_id).version == 4


def test_untrusted_request_id_is_replaced():
    client = make_client()

    response = client.get(
        "/health",
        headers={
            "X-Request-ID": "untrusted-request-id",
        },
    )

    request_id = response.headers["x-request-id"]

    assert request_id != "untrusted-request-id"
    assert UUID(request_id).version == 4


def test_rate_limit_response_has_security_headers():
    app = create_app(
        protection_settings=RequestProtectionSettings(
            rate_limit_enabled=True,
            general_requests_per_minute=1,
            log_requests=False,
        ),
    )

    with TestClient(app) as client:

        client.get("/api/v1/nonexistent")

        response = client.get("/api/v1/nonexistent")

        assert response.status_code == 429
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert "x-request-id" in response.headers
        assert int(response.headers["retry-after"]) >= 1


@pytest.mark.parametrize(
    ("path", "method", "expected"),
    [
        ("/health", "GET", "health"),
        ("/api/v1/auth/me", "GET", "authentication"),
        (BASE + "/upload", "POST", "upload"),
        (BASE + "/example/query", "POST", "ai_query"),
        (BASE + "/example/agent", "POST", "agent"),
        (BASE + "/example", "GET", "dataset"),
    ],
)
def test_request_classification(path, method, expected):
    assert classify_request(path, method) == expected


def test_request_logging_excludes_sensitive_data(caplog):

    client = make_client()

    with caplog.at_level(
        logging.INFO,
        logger="uvicorn.error",
    ):
        response = client.get(
            BASE + "/private-dataset-id",
            params={"secret": "private-query-value"},
            headers={
                "Authorization": "Bearer private-token",
            },
        )

    assert response.status_code == 200

    records = [
        record.getMessage()
        for record in caplog.records
        if record.getMessage().startswith("request_complete ")
    ]

    assert len(records) == 1

    message = records[0]

    assert "private-dataset-id" not in message
    assert "private-query-value" not in message
    assert "private-token" not in message

    metadata = json.loads(
        message.removeprefix("request_complete ")
    )

    assert set(metadata) == {
        "request_id",
        "method",
        "category",
        "status_code",
        "duration_ms",
    }

    assert metadata["method"] == "GET"
    assert metadata["category"] == "dataset"
    assert metadata["status_code"] == 200
    assert metadata["duration_ms"] >= 0
    assert metadata["request_id"] == response.headers["x-request-id"]
