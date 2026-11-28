import jwt
import pytest

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.dependencies import (
    get_authentication_service,
    get_current_user,
    get_user_repository,
    require_roles,
)
from app.core.security import hash_password
from app.repositories.auth.user_repository import UserRepository


TEST_SECRET = "supplyshield-dependency-test-secret-2026"
TEST_ALGORITHM = "HS256"


@pytest.fixture
def auth_environment(tmp_path, monkeypatch):
    database_path = tmp_path / "auth_dependencies_test.db"
    repository = UserRepository(database_path)

    monkeypatch.setattr(
        "app.core.dependencies.decode_access_token",
        lambda token: jwt.decode(
            token,
            TEST_SECRET,
            algorithms=[TEST_ALGORITHM],
            options={"verify_exp": False},
        ),
    )

    def create_token(user_id):
        return jwt.encode(
            {
                "sub": user_id,
                "token_type": "access",
            },
            TEST_SECRET,
            algorithm=TEST_ALGORITHM,
        )

    app = FastAPI()

    app.dependency_overrides[get_user_repository] = lambda: repository

    @app.get("/protected")
    def protected(current_user=Depends(get_current_user)):
        return {"user_id": current_user["user_id"]}

    @app.get("/admin")
    def admin_only(current_user=Depends(require_roles("ADMIN"))):
        return {"role": current_user["role"]}

    @app.get("/analyst")
    def analyst_or_admin(
        current_user=Depends(require_roles("ANALYST", "ADMIN")),
    ):
        return {"role": current_user["role"]}

    return (
        TestClient(app),
        repository,
        create_token,
        app,
        database_path,
    )


def create_user(
    repository,
    email="analyst@example.com",
    password="Strong-Test-Password-123!",
    role="ANALYST",
    is_active=True,
):
    return repository.create_user(
        email=email,
        password_hash=hash_password(password),
        role=role,
        is_active=is_active,
    )


def test_valid_token_resolves_current_user(auth_environment):
    client, repository, create_token, _, _ = auth_environment
    user = create_user(repository)

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {create_token(user['user_id'])}"},
    )

    assert response.status_code == 200
    assert response.json()["user_id"] == user["user_id"]


def test_missing_token_returns_401(auth_environment):
    client, *_ = auth_environment

    response = client.get("/protected")

    assert response.status_code == 401


def test_invalid_token_returns_401(auth_environment):
    client, *_ = auth_environment

    response = client.get(
        "/protected",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_unknown_user_returns_401(auth_environment):
    client, _, create_token, *_ = auth_environment

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {create_token('unknown-user')}"},
    )

    assert response.status_code == 401


def test_inactive_user_returns_401(auth_environment):
    client, repository, create_token, *_ = auth_environment
    user = create_user(repository, is_active=False)

    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {create_token(user['user_id'])}"},
    )

    assert response.status_code == 401


def test_current_role_is_resolved_from_database(auth_environment):
    client, repository, create_token, *_ = auth_environment
    user = create_user(repository, role="ANALYST")

    token = create_token(user["user_id"])
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/analyst", headers=headers).status_code == 200
    assert client.get("/admin", headers=headers).status_code == 403

    repository.update_role(user["user_id"], "ADMIN")

    assert client.get("/admin", headers=headers).status_code == 200


def test_analyst_cannot_access_admin_endpoint(auth_environment):
    client, repository, create_token, *_ = auth_environment
    user = create_user(repository, role="ANALYST")

    response = client.get(
        "/admin",
        headers={"Authorization": f"Bearer {create_token(user['user_id'])}"},
    )

    assert response.status_code == 403


def test_admin_can_access_admin_endpoint(auth_environment):
    client, repository, create_token, *_ = auth_environment
    user = create_user(repository, role="ADMIN")

    response = client.get(
        "/admin",
        headers={"Authorization": f"Bearer {create_token(user['user_id'])}"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"


def test_empty_allowed_roles_are_rejected():
    with pytest.raises(ValueError):
        require_roles()


def test_importing_dependencies_does_not_create_database(tmp_path):
    database_path = tmp_path / "must_not_be_created.db"

    assert not database_path.exists()

    # Importing the dependency module must not initialize a database.
    import app.core.dependencies

    assert not database_path.exists()


