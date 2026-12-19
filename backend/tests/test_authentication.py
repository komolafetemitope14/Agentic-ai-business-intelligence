"""Tests for JWT access-token verification."""

from datetime import datetime, timezone

import jwt
import pytest

from cryptography.hazmat.primitives import (
    serialization,
)

from cryptography.hazmat.primitives.asymmetric import (
    rsa,
)

from fastapi.testclient import TestClient

from pydantic import ValidationError

from backend.app.core.authentication import (
    AuthenticationSettings,
    AuthenticationConfigurationError,
)

from backend.app.core.config import Settings

from backend.app.main import create_app


ISSUER = "https://identity.example.test"

AUDIENCE = "agentic-bi-api"

DATASET_ID = "00000000-0000-4000-8000-000000000001"


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )


@pytest.fixture(scope="module")
def public_key_file(
    tmp_path_factory,
    signing_key,
):
    directory = tmp_path_factory.mktemp(
        "authentication"
    )

    path = directory / "public.pem"

    path.write_bytes(
        signing_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=(
                serialization.PublicFormat
                .SubjectPublicKeyInfo
            ),
        )
    )

    return path


@pytest.fixture
def authentication_settings(
    public_key_file,
):
    return AuthenticationSettings(
        _env_file=None,
        mode="local_jwt",
        issuer=ISSUER,
        audience=AUDIENCE,
        public_key_file=public_key_file,
    )


def make_token(
    signing_key,
    overrides=None,
    token_type="at+jwt",
):
    now = int(
        datetime.now(
            timezone.utc
        ).timestamp()
    )

    claims = {
        "iss": ISSUER,
        "sub": "test-user",
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + 600,
        "scope": "bi:access",
    }

    if overrides is not None:
        claims.update(overrides)

    return jwt.encode(
        claims,
        signing_key,
        algorithm="RS256",
        headers={
            "typ": token_type,
        },
    )


@pytest.fixture
def client(
    authentication_settings,
):
    settings = Settings(
        _env_file=None,
        app_environment="testing",
        api_allowed_hosts=["testserver"],
    )

    application = create_app(
        settings,
        authentication_settings,
    )

    with TestClient(application) as test_client:
        yield test_client


def test_public_health_endpoint(client):

    response = client.get("/health")

    assert response.status_code == 200


def test_missing_access_token(client):

    response = client.get(
        "/api/v1/auth/me"
    )

    assert response.status_code == 401

    assert (
        response.headers["WWW-Authenticate"]
        == "Bearer"
    )


def test_valid_access_token(
    client,
    signing_key,
):
    token = make_token(signing_key)

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    assert response.json() == {
        "issuer": ISSUER,
        "subject": "test-user",
        "scopes": ["bi:access"],
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "https://wrong.example.test"},
        {"aud": "wrong-api"},
        {"sub": ""},
        {"exp": 1},
        {"iat": 4102444800},
        {"scope": ["bi:access"]},
    ],
)
def test_invalid_token_claims(
    client,
    signing_key,
    overrides,
):
    token = make_token(
        signing_key,
        overrides=overrides,
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401


def test_missing_access_scope(
    client,
    signing_key,
):
    token = make_token(
        signing_key,
        overrides={
            "scope": "other:access"
        },
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 403


def test_wrong_token_type(
    client,
    signing_key,
):
    token = make_token(
        signing_key,
        token_type="JWT",
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401


def test_invalid_signature(client):

    untrusted_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    token = make_token(
        untrusted_key
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401


def test_malformed_token(client):

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401


def test_wrong_authorization_scheme(client):

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Basic invalid",
        },
    )

    assert response.status_code == 401


def test_excessive_token_lifetime(
    client,
    signing_key,
):
    now = int(
        datetime.now(
            timezone.utc
        ).timestamp()
    )

    token = make_token(
        signing_key,
        overrides={
            "iat": now,
            "exp": now + 7200,
        },
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "suffix",
    [
        "",
        "/preview",
        "/metrics",
        "/revenue-by-region",
        "/revenue-by-product",
    ],
)
def test_dataset_routes_require_authentication(
    client,
    suffix,
):
    response = client.get(
        f"/api/v1/datasets/{DATASET_ID}{suffix}"
    )

    assert response.status_code == 401


def test_upload_requires_authentication(client):

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": (
                "example.csv",
                b"revenue\n100\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 401


def test_ai_query_requires_authentication(client):

    response = client.post(
        f"/api/v1/datasets/{DATASET_ID}/query",
        json={
            "question": "What is the total revenue?"
        },
    )

    assert response.status_code == 401


def test_agent_requires_authentication(client):

    response = client.post(
        f"/api/v1/datasets/{DATASET_ID}/agent",
        json={
            "objective": "Analyze business performance.",
            "allow_external_ai": True,
        },
    )

    assert response.status_code == 401


def test_missing_authentication_configuration():

    with pytest.raises(ValidationError):

        AuthenticationSettings(
            _env_file=None,
            mode="local_jwt",
            issuer="",
            audience="",
            public_key_file=None,
        )


def test_missing_public_key(
    tmp_path,
):
    authentication_settings = AuthenticationSettings(
        _env_file=None,
        mode="local_jwt",
        issuer=ISSUER,
        audience=AUDIENCE,
        public_key_file=tmp_path / "missing.pem",
    )

    settings = Settings(
        _env_file=None,
        app_environment="testing",
    )

    with pytest.raises(
        AuthenticationConfigurationError
    ):
        create_app(
            settings,
            authentication_settings,
        )


def test_disabled_authentication_not_a_fake_identity():

    application = create_app(
        Settings(
            _env_file=None,
            app_environment="testing",
            api_allowed_hosts=["testserver"],
        ),
        AuthenticationSettings(
            _env_file=None,
            mode="disabled",
        ),
    )

    with TestClient(application) as client:

        response = client.get(
            "/api/v1/auth/me"
        )

        assert response.status_code == 503
