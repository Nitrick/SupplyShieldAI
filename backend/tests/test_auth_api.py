import jwt
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.auth import router as auth_router
from app.core.dependencies import get_authentication_service
from app.core.security import hash_password
from app.repositories.auth.user_repository import UserRepository
from app.services.auth.authentication_service import AuthenticationService


TEST_SECRET = "supplyshield-api-test-secret-2026"
TEST_ALGORITHM = "HS256"


@pytest.fixture
def auth_api(tmp_path, monkeypatch):
    database_path = tmp_path / "auth_api_test.db"
    repository = UserRepository(database_path)

    def create_token(user_id):
        return jwt.encode(
            {
                "sub": user_id,
                "token_type": "access",
            },
            TEST_SECRET,
            algorithm=TEST_ALGORITHM,
        )

    monkeypatch.setattr(
        "app.services.auth.authentication_service.create_access_token",
        lambda subject: create_token(subject),
    )

    monkeypatch.setattr(
        "app.core.dependencies.decode_access_token",
        lambda token: jwt.decode(
            token,
            TEST_SECRET,
            algorithms=[TEST_ALGORITHM],
            options={"verify_exp": False},
        ),
    )

    auth_service = AuthenticationService(repository)

    app = FastAPI()
    app.include_router(auth_router, prefix="/api")

    app.dependency_overrides[get_authentication_service] = (
        lambda: auth_service
    )

    return TestClient(app), repository, create_token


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


def test_login_returns_access_token_and_public_user(auth_api):
    client, repository, _ = auth_api
    user = create_user(repository)

    response = client.post(
        "/api/auth/login",
        data={
            "username": "analyst@example.com",
            "password": "Strong-Test-Password-123!",
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900

    assert body["user"]["user_id"] == user["user_id"]
    assert body["user"]["email"] == "analyst@example.com"
    assert body["user"]["role"] == "ANALYST"

    assert "password_hash" not in body["user"]


def test_login_updates_last_login(auth_api):
    client, repository, _ = auth_api
    user = create_user(repository)

    response = client.post(
        "/api/auth/login",
        data={
            "username": "analyst@example.com",
            "password": "Strong-Test-Password-123!",
        },
    )

    assert response.status_code == 200

    updated_user = repository.get_user_by_id(user["user_id"])

    assert updated_user["last_login_at"] is not None


def test_login_rejects_incorrect_password(auth_api):
    client, repository, _ = auth_api
    create_user(repository)

    response = client.post(
        "/api/auth/login",
        data={
            "username": "analyst@example.com",
            "password": "Wrong-Password",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_rejects_unknown_email(auth_api):
    client, _, _ = auth_api

    response = client.post(
        "/api/auth/login",
        data={
            "username": "unknown@example.com",
            "password": "Strong-Test-Password-123!",
        },
    )

    assert response.status_code == 401


def test_login_rejects_inactive_user(auth_api):
    client, repository, _ = auth_api
    create_user(repository, is_active=False)

    response = client.post(
        "/api/auth/login",
        data={
            "username": "analyst@example.com",
            "password": "Strong-Test-Password-123!",
        },
    )

    assert response.status_code == 401


def test_me_returns_authenticated_user(auth_api):
    client, repository, create_token = auth_api
    user = create_user(repository)

    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {create_token(user['user_id'])}"
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["user_id"] == user["user_id"]
    assert body["email"] == "analyst@example.com"
    assert body["role"] == "ANALYST"
    assert "password_hash" not in body


def test_me_rejects_missing_token(auth_api):
    client, _, _ = auth_api

    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_me_rejects_invalid_token(auth_api):
    client, _, _ = auth_api

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_me_rejects_inactive_user(auth_api):
    client, repository, create_token = auth_api
    user = create_user(repository, is_active=False)

    response = client.get(
        "/api/auth/me",
        headers={
            "Authorization": f"Bearer {create_token(user['user_id'])}"
        },
    )

    assert response.status_code == 401


def test_me_reflects_current_database_role(auth_api):
    client, repository, create_token = auth_api
    user = create_user(repository, role="ANALYST")

    headers = {
        "Authorization": f"Bearer {create_token(user['user_id'])}"
    }

    first_response = client.get("/api/auth/me", headers=headers)

    assert first_response.status_code == 200
    assert first_response.json()["role"] == "ANALYST"

    repository.update_role(user["user_id"], "DOMAIN_EXPERT")

    second_response = client.get("/api/auth/me", headers=headers)

    assert second_response.status_code == 200
    assert second_response.json()["role"] == "DOMAIN_EXPERT"


def test_login_requires_form_fields(auth_api):
    client, _, _ = auth_api

    response = client.post(
        "/api/auth/login",
        json={
            "email": "analyst@example.com",
            "password": "Strong-Test-Password-123!",
        },
    )

    assert response.status_code == 422


