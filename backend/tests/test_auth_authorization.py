import jwt
import pytest

from fastapi.testclient import TestClient

from app.api.routes.auth import router as auth_router
from app.core.config import settings
from app.core.dependencies import (
    get_auth_audit_repository,
    get_authentication_service,
    get_user_repository,
)
from app.core.security import hash_password
from app.main import app
from app.repositories.auth.audit_repository import AuthAuditRepository
from app.repositories.auth.user_repository import UserRepository
from app.services.auth.authentication_service import AuthenticationService


TEST_SECRET = "supplyshield-api-authorization-test-secret-2026"


@pytest.fixture
def enforced_api(tmp_path, monkeypatch):
    database_path = tmp_path / "authorization.db"
    repository = UserRepository(database_path)
    audit = AuthAuditRepository(database_path)
    service = AuthenticationService(repository)

    admin = repository.create_user(
        email="admin@example.com",
        password_hash=hash_password("Strong-Admin-Password-123!"),
        role="ADMIN",
    )
    analyst = repository.create_user(
        email="analyst@example.com",
        password_hash=hash_password("Strong-Analyst-Password-123!"),
        role="ANALYST",
    )
    expert = repository.create_user(
        email="expert@example.com",
        password_hash=hash_password("Strong-Expert-Password-123!"),
        role="DOMAIN_EXPERT",
    )

    monkeypatch.setattr(settings, "auth_enforcement_enabled", True)
    monkeypatch.setattr(
        "app.core.dependencies.decode_access_token",
        lambda token: jwt.decode(
            token,
            TEST_SECRET,
            algorithms=["HS256"],
            options={"verify_exp": False},
        ),
    )
    app.dependency_overrides[get_user_repository] = lambda: repository
    app.dependency_overrides[get_authentication_service] = lambda: service
    app.dependency_overrides[get_auth_audit_repository] = lambda: audit

    def token(user):
        return jwt.encode(
            {"sub": user["user_id"], "token_type": "access"},
            TEST_SECRET,
            algorithm="HS256",
        )

    try:
        yield TestClient(app), repository, admin, analyst, expert, token
    finally:
        app.dependency_overrides.pop(get_user_repository, None)
        app.dependency_overrides.pop(get_authentication_service, None)
        app.dependency_overrides.pop(get_auth_audit_repository, None)


def auth_header(user, token):
    return {"Authorization": f"Bearer {token(user)}"}


def test_business_api_requires_authentication(enforced_api):
    client, *_ = enforced_api

    response = client.get("/api/gdelt/events?limit=1")

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Authentication is required for this resource."
    )


def test_analyst_cannot_use_admin_user_lifecycle(enforced_api):
    client, _, _, analyst, _, token = enforced_api

    response = client.get(
        "/api/auth/users",
        headers=auth_header(analyst, token),
    )

    assert response.status_code == 403


def test_admin_can_create_update_and_audit_users(enforced_api):
    client, repository, admin, _, _, token = enforced_api
    admin_headers = auth_header(admin, token)

    create_response = client.post(
        "/api/auth/users",
        headers=admin_headers,
        json={
            "email": "new-user@example.com",
            "password": "Strong-New-User-Password-123!",
            "role": "ANALYST",
        },
    )

    assert create_response.status_code == 201
    created = create_response.json()
    assert created["email"] == "new-user@example.com"
    assert created["role"] == "ANALYST"
    assert "password_hash" not in created

    role_response = client.patch(
        f"/api/auth/users/{created['user_id']}/role",
        headers=admin_headers,
        json={"role": "DOMAIN_EXPERT"},
    )
    assert role_response.status_code == 200
    assert role_response.json()["role"] == "DOMAIN_EXPERT"

    active_response = client.patch(
        f"/api/auth/users/{created['user_id']}/active",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert active_response.status_code == 200
    assert active_response.json()["is_active"] is False

    audit_response = client.get(
        "/api/auth/audit",
        headers=admin_headers,
    )
    assert audit_response.status_code == 200
    actions = [event["action"] for event in audit_response.json()["events"]]
    assert "USER_CREATED" in actions
    assert "USER_ROLE_UPDATED" in actions
    assert "USER_ACTIVATION_UPDATED" in actions
    assert repository.get_user_by_id(created["user_id"])["is_active"] is False


def test_analyst_cannot_approve_agentic_run(enforced_api):
    client, _, _, analyst, _, token = enforced_api

    response = client.post(
        "/api/agentic/runs/not-authorized/approval",
        headers=auth_header(analyst, token),
        json={
            "decision": "REJECT",
            "comment": "Analyst access test.",
        },
    )

    assert response.status_code == 403


def test_analyst_cannot_delete_agentic_run(enforced_api):
    client, _, _, analyst, _, token = enforced_api

    response = client.delete(
        "/api/agentic/runs/not-authorized",
        headers=auth_header(analyst, token),
    )

    assert response.status_code == 403
