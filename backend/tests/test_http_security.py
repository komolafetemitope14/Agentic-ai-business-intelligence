"""Tests for application configuration and HTTP security."""

import pytest

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.core.config import Settings

from backend.app.main import create_app


def build_settings(
    **overrides,
) -> Settings:
    """Construct isolated application settings."""

    values = {
        "app_environment": "testing",
        "api_allowed_hosts": [
            "testserver",
            "localhost",
            "127.0.0.1",
        ],
        "api_docs_enabled": True,
    }

    values.update(overrides)

    return Settings(
        _env_file=None,
        **values,
    )


def test_health_endpoint():
    application = create_app(
        build_settings()
    )

    with TestClient(application) as client:

        response = client.get("/health")

        assert response.status_code == 200

        assert response.json() == {
            "status": "healthy"
        }


def test_security_response_headers():
    application = create_app(
        build_settings()
    )

    with TestClient(application) as client:

        response = client.get("/health")

        assert (
            response.headers[
                "X-Content-Type-Options"
            ]
            == "nosniff"
        )

        assert (
            response.headers["X-Frame-Options"]
            == "DENY"
        )

        assert (
            response.headers["Referrer-Policy"]
            == "no-referrer"
        )

        assert (
            response.headers["Cache-Control"]
            == "no-store"
        )


def test_untrusted_host_rejected():
    application = create_app(
        build_settings()
    )

    with TestClient(application) as client:

        response = client.get(
            "/health",
            headers={
                "Host": "untrusted.example"
            },
        )

        assert response.status_code == 400

        assert (
            response.headers["Cache-Control"]
            == "no-store"
        )


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "127.0.0.1",
        "testserver",
    ],
)
def test_allowed_hosts(host):
    application = create_app(
        build_settings()
    )

    with TestClient(application) as client:

        response = client.get(
            "/health",
            headers={"Host": host},
        )

        assert response.status_code == 200


@pytest.mark.parametrize(
    "hosts",
    [
        [],
        ["*"],
        ["*.example.com"],
        ["https://example.com"],
        ["example.com:8000"],
        ["example.com/path"],
        [""],
        ["bad..example.com"],
    ],
)
def test_invalid_allowed_hosts(hosts):

    with pytest.raises(ValidationError):

        build_settings(
            api_allowed_hosts=hosts
        )


def test_host_normalization():
    settings = build_settings(
        api_allowed_hosts=[
            "LOCALHOST",
            "localhost",
            " testserver ",
        ]
    )

    assert settings.api_allowed_hosts == [
        "localhost",
        "testserver",
    ]


def test_docs_enabled():
    application = create_app(
        build_settings(
            api_docs_enabled=True
        )
    )

    with TestClient(application) as client:

        assert client.get(
            "/openapi.json"
        ).status_code == 200

        assert client.get(
            "/docs"
        ).status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/docs",
        "/redoc",
        "/openapi.json",
    ],
)
def test_docs_disabled(path):
    application = create_app(
        build_settings(
            api_docs_enabled=False
        )
    )

    with TestClient(application) as client:

        assert client.get(
            path
        ).status_code == 404


def test_production_startup_blocked():

    with pytest.raises(
        RuntimeError,
        match="Production startup is disabled",
    ):

        create_app(
            build_settings(
                app_environment="production"
            )
        )


def test_not_found_security_headers():
    application = create_app(
        build_settings()
    )

    with TestClient(application) as client:

        response = client.get(
            "/nonexistent-endpoint"
        )

        assert response.status_code == 404

        assert (
            response.headers["Cache-Control"]
            == "no-store"
        )


def test_application_routes_preserved():
    application = create_app(
        build_settings()
    )

    paths = set(
        application.openapi()["paths"]
    )

    assert "/" in paths
    assert "/health" in paths

    assert any(
        path.startswith("/api/v1/datasets")
        for path in paths
    )
