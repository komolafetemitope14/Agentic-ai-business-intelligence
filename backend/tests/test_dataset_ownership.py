"""Verify authenticated dataset ownership isolation."""

from datetime import datetime, timezone
from uuid import uuid4

import jwt
import pytest

from cryptography.hazmat.primitives import (
    serialization,
)

from cryptography.hazmat.primitives.asymmetric import (
    rsa,
)

from fastapi.testclient import TestClient

from backend.app.core.authentication import (
    AuthenticationSettings,
)

from backend.app.core.config import (
    PROJECT_ROOT,
    Settings,
)

from backend.app.main import create_app

from backend.app.services.storage import (
    DatasetStorageService,
    StorageError,
)


ISSUER = "https://identity.example.test"

AUDIENCE = "agentic-bi-api"


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )


@pytest.fixture(scope="module")
def public_key_file(
    signing_key,
    tmp_path_factory,
):
    directory = tmp_path_factory.mktemp(
        "ownership-keys"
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
def client(
    tmp_path,
    public_key_file,
):
    configuration = Settings(
        _env_file=None,
        app_environment="testing",
        api_allowed_hosts=["testserver"],
    )

    authentication = AuthenticationSettings(
        _env_file=None,
        mode="local_jwt",
        issuer=ISSUER,
        audience=AUDIENCE,
        public_key_file=public_key_file,
    )

    application = create_app(
        configuration,
        authentication,
    )

    # Use temporary storage without overriding the
    # real authentication or storage dependencies.

    application.state.dataset_upload_directory = (
        tmp_path / "uploads"
    )

    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture
def user_headers(signing_key):

    def build_headers(subject):

        now = int(
            datetime.now(
                timezone.utc
            ).timestamp()
        )

        token = jwt.encode(
            {
                "iss": ISSUER,
                "sub": subject,
                "aud": AUDIENCE,
                "iat": now,
                "exp": now + 600,
                "scope": "bi:access",
            },
            signing_key,
            algorithm="RS256",
            headers={"typ": "at+jwt"},
        )

        return {
            "Authorization": f"Bearer {token}"
        }

    return build_headers


@pytest.fixture
def csv_content():
    return (
        PROJECT_ROOT
        / "data"
        / "samples"
        / "sales.csv"
    ).read_bytes()


def upload_dataset(
    client,
    headers,
    content,
):
    response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "sales.csv",
                content,
                "text/csv",
            ),
        },
    )

    assert response.status_code == 201

    return response.json()["dataset_id"]


@pytest.fixture
def owned_dataset(
    client,
    user_headers,
    csv_content,
):
    return upload_dataset(
        client,
        user_headers("user-a"),
        csv_content,
    )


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
def test_owner_can_access_dataset(
    client,
    user_headers,
    owned_dataset,
    suffix,
):
    response = client.get(
        f"/api/v1/datasets/{owned_dataset}{suffix}",
        headers=user_headers("user-a"),
    )

    assert response.status_code == 200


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
def test_other_user_cannot_access_dataset(
    client,
    user_headers,
    owned_dataset,
    suffix,
):
    response = client.get(
        f"/api/v1/datasets/{owned_dataset}{suffix}",
        headers=user_headers("user-b"),
    )

    assert response.status_code == 404

    assert response.json() == {
        "detail": "Dataset not found."
    }


def test_cross_owner_ai_query_rejected(
    client,
    user_headers,
    owned_dataset,
    monkeypatch,
):
    def unexpected_provider(*args, **kwargs):
        pytest.fail(
            "Unauthorized request invoked the AI provider."
        )

    monkeypatch.setattr(
        "backend.app.api.routes.query.create_llm_provider",
        unexpected_provider,
    )

    response = client.post(
        f"/api/v1/datasets/{owned_dataset}/query",
        headers=user_headers("user-b"),
        json={
            "question": "What is the total revenue?"
        },
    )

    assert response.status_code == 404


def test_cross_owner_agent_rejected(
    client,
    user_headers,
    owned_dataset,
    monkeypatch,
):
    def unexpected_agent(*args, **kwargs):
        pytest.fail(
            "Unauthorized request invoked an agent."
        )

    monkeypatch.setattr(
        "backend.app.api.routes.agent.AgentService",
        unexpected_agent,
    )

    response = client.post(
        f"/api/v1/datasets/{owned_dataset}/agent",
        headers=user_headers("user-b"),
        json={
            "objective": "Analyze business performance.",
            "allow_external_ai": True,
        },
    )

    assert response.status_code == 404


def test_users_have_separate_uploads(
    client,
    user_headers,
    owned_dataset,
    csv_content,
):
    second_dataset = upload_dataset(
        client,
        user_headers("user-b"),
        csv_content,
    )

    assert second_dataset != owned_dataset

    assert client.get(
        f"/api/v1/datasets/{second_dataset}",
        headers=user_headers("user-b"),
    ).status_code == 200

    assert client.get(
        f"/api/v1/datasets/{second_dataset}",
        headers=user_headers("user-a"),
    ).status_code == 404


def test_missing_and_unowned_data_are_indistinguishable(
    client,
    user_headers,
    owned_dataset,
):
    headers = user_headers("user-b")

    unauthorized = client.get(
        f"/api/v1/datasets/{owned_dataset}",
        headers=headers,
    )

    missing = client.get(
        f"/api/v1/datasets/{uuid4()}",
        headers=headers,
    )

    assert unauthorized.status_code == 404
    assert missing.status_code == 404

    assert unauthorized.json() == missing.json()


def test_legacy_dataset_not_assigned_to_user(
    client,
    user_headers,
    csv_content,
):
    storage = DatasetStorageService(
        client.app.state.dataset_upload_directory
    )

    dataset_id, _ = storage.save_dataset(
        csv_content
    )

    response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=user_headers("user-a"),
    )

    assert response.status_code == 404


def test_disabled_mode_cannot_read_owned_dataset(
    client,
    owned_dataset,
):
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

    application.state.dataset_upload_directory = (
        client.app.state.dataset_upload_directory
    )

    with TestClient(application) as legacy_client:

        response = legacy_client.get(
            f"/api/v1/datasets/{owned_dataset}"
        )

        assert response.status_code == 404


def test_owner_namespace_is_deterministic(tmp_path):

    first = DatasetStorageService.for_owner(
        ISSUER,
        "user-a",
        tmp_path,
    )

    second = DatasetStorageService.for_owner(
        ISSUER,
        "user-a",
        tmp_path,
    )

    assert (
        first.upload_directory
        == second.upload_directory
    )


def test_different_issuers_are_isolated(tmp_path):

    first = DatasetStorageService.for_owner(
        "https://issuer-a.example.test",
        "same-subject",
        tmp_path,
    )

    second = DatasetStorageService.for_owner(
        "https://issuer-b.example.test",
        "same-subject",
        tmp_path,
    )

    assert (
        first.upload_directory
        != second.upload_directory
    )


def test_subject_cannot_control_storage_path(tmp_path):

    service = DatasetStorageService.for_owner(
        ISSUER,
        "../../outside/secret",
        tmp_path,
    )

    assert (
        service.upload_directory.parent
        == tmp_path / "owners"
    )

    assert len(
        service.upload_directory.name
    ) == 64


def test_cross_owner_delete_rejected(
    tmp_path,
    csv_content,
):
    owner = DatasetStorageService.for_owner(
        ISSUER,
        "user-a",
        tmp_path,
    )

    other = DatasetStorageService.for_owner(
        ISSUER,
        "user-b",
        tmp_path,
    )

    dataset_id, path = owner.save_dataset(
        csv_content
    )

    with pytest.raises(StorageError):
        other.delete_dataset(dataset_id)

    assert path.is_file()


def test_symbolic_link_dataset_rejected(
    tmp_path,
    csv_content,
):
    owner = DatasetStorageService.for_owner(
        ISSUER,
        "user-a",
        tmp_path,
    )

    other = DatasetStorageService.for_owner(
        ISSUER,
        "user-b",
        tmp_path,
    )

    dataset_id, path = owner.save_dataset(
        csv_content
    )

    linked_path = (
        other.upload_directory
        / f"{dataset_id}.csv"
    )

    linked_path.symlink_to(path)

    with pytest.raises(StorageError):
        other.get_dataset_path(dataset_id)
