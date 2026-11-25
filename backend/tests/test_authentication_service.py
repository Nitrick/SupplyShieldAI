import pytest

import jwt

from app.core.security import decode_access_token, hash_password
from app.repositories.auth.user_repository import UserRepository
from app.services.auth.authentication_service import (
    AuthenticationError,
    AuthenticationService,
)


TEST_SECRET = "supplyshield-service-test-secret-2026"


@pytest.fixture
def service(tmp_path, monkeypatch):
    database_path = tmp_path / "authentication_service_test.db"
    repository = UserRepository(database_path)

    monkeypatch.setattr(
        "app.services.auth.authentication_service.create_access_token",
        lambda subject: jwt.encode(
            {
                "sub": subject,
                "token_type": "access",
            },
            TEST_SECRET,
            algorithm="HS256",
        ),
    )

    return AuthenticationService(repository), repository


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


def test_successful_authentication_returns_access_token(service):
    auth_service, repository = service
    user = create_user(repository)

    result = auth_service.authenticate(
        "analyst@example.com",
        "Strong-Test-Password-123!",
    )

    assert result["access_token"]
    assert result["token_type"] == "bearer"
    assert result["expires_in"] == 900
    assert result["user"]["user_id"] == user["user_id"]
    assert result["user"]["role"] == "ANALYST"
    assert "password_hash" not in result["user"]


def test_successful_authentication_updates_last_login(service):
    auth_service, repository = service
    user = create_user(repository)

    auth_service.authenticate(
        "analyst@example.com",
        "Strong-Test-Password-123!",
    )

    updated = repository.get_user_by_id(user["user_id"])

    assert updated["last_login_at"] is not None


def test_authentication_rejects_unknown_email(service):
    auth_service, _ = service

    with pytest.raises(AuthenticationError):
        auth_service.authenticate(
            "unknown@example.com",
            "Strong-Test-Password-123!",
        )


def test_authentication_rejects_incorrect_password(service):
    auth_service, repository = service
    create_user(repository)

    with pytest.raises(AuthenticationError):
        auth_service.authenticate(
            "analyst@example.com",
            "Wrong-Password",
        )


def test_authentication_rejects_inactive_user(service):
    auth_service, repository = service

    create_user(
        repository,
        is_active=False,
    )

    with pytest.raises(AuthenticationError):
        auth_service.authenticate(
            "analyst@example.com",
            "Strong-Test-Password-123!",
        )


def test_authentication_rejects_empty_password(service):
    auth_service, repository = service
    create_user(repository)

    with pytest.raises(AuthenticationError):
        auth_service.authenticate(
            "analyst@example.com",
            "",
        )


def test_authenticated_user_returns_current_role(service):
    auth_service, repository = service
    user = create_user(repository)

    repository.update_role(
        user["user_id"],
        "DOMAIN_EXPERT",
    )

    authenticated_user = auth_service.get_authenticated_user(
        user["user_id"]
    )

    assert authenticated_user["role"] == "DOMAIN_EXPERT"


def test_authenticated_user_rejects_deactivated_account(service):
    auth_service, repository = service
    user = create_user(repository)

    repository.set_active(
        user["user_id"],
        False,
    )

    with pytest.raises(AuthenticationError):
        auth_service.get_authenticated_user(user["user_id"])


def test_authenticated_user_rejects_unknown_id(service):
    auth_service, _ = service

    with pytest.raises(AuthenticationError):
        auth_service.get_authenticated_user(
            "unknown-user-id"
        )


def test_public_user_never_contains_password_hash(service):
    auth_service, repository = service
    user = create_user(repository)

    public_user = auth_service.get_authenticated_user(
        user["user_id"]
    )

    assert "password_hash" not in public_user
