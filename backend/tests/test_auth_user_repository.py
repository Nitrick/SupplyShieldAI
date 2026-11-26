import sqlite3
import uuid

import pytest

from app.repositories.auth.user_repository import (
    DuplicateEmailError,
    UserRepository,
)
from app.core.security import hash_password, verify_password


@pytest.fixture
def repository(tmp_path):
    database_path = tmp_path / "authentication_test.db"
    return UserRepository(database_path)


def create_test_user(repository, email="analyst@example.com", role="ANALYST"):
    password = "Strong-Test-Password-123!"

    return repository.create_user(
        email=email,
        password_hash=hash_password(password),
        role=role,
    )


def test_create_user_persists_valid_user(repository):
    user = create_test_user(repository)

    assert user["email"] == "analyst@example.com"
    assert user["role"] == "ANALYST"
    assert user["is_active"] is True
    assert uuid.UUID(user["user_id"])
    assert user["created_at"]
    assert user["updated_at"]
    assert user["last_login_at"] is None


def test_repository_stores_only_password_hash(repository):
    password = "Strong-Test-Password-123!"
    password_hash = hash_password(password)

    user = repository.create_user(
        "analyst@example.com",
        password_hash,
        "ANALYST",
    )

    assert user["password_hash"] != password
    assert user["password_hash"].startswith("$argon2id$")
    assert verify_password(password, user["password_hash"])


def test_email_is_normalized(repository):
    user = create_test_user(
        repository,
        email="  Analyst@Example.COM  ",
    )

    assert user["email"] == "analyst@example.com"


def test_duplicate_email_is_rejected_case_insensitively(repository):
    create_test_user(repository)

    with pytest.raises(DuplicateEmailError):
        create_test_user(
            repository,
            email="ANALYST@EXAMPLE.COM",
        )


@pytest.mark.parametrize(
    "role",
    ["INVALID", "", "SUPER_ADMIN", "USER"],
)
def test_invalid_role_is_rejected(repository, role):
    with pytest.raises(ValueError):
        create_test_user(repository, role=role)


def test_invalid_email_is_rejected(repository):
    with pytest.raises(ValueError):
        create_test_user(repository, email="invalid-email")


def test_empty_password_hash_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.create_user(
            "analyst@example.com",
            "",
            "ANALYST",
        )


def test_non_argon2_hash_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.create_user(
            "analyst@example.com",
            "plain-text-password",
            "ANALYST",
        )


def test_get_user_by_email_is_case_insensitive(repository):
    created = create_test_user(repository)

    fetched = repository.get_user_by_email(
        "ANALYST@EXAMPLE.COM"
    )

    assert fetched["user_id"] == created["user_id"]


def test_get_user_by_id(repository):
    created = create_test_user(repository)

    fetched = repository.get_user_by_id(created["user_id"])

    assert fetched["email"] == created["email"]


def test_unknown_user_returns_none(repository):
    assert repository.get_user_by_email("unknown@example.com") is None
    assert repository.get_user_by_id(str(uuid.uuid4())) is None


def test_inactive_user_is_persisted(repository):
    user = repository.create_user(
        "inactive@example.com",
        hash_password("Strong-Test-Password-123!"),
        "ANALYST",
        is_active=False,
    )

    fetched = repository.get_user_by_id(user["user_id"])

    assert fetched["is_active"] is False


def test_update_last_login(repository):
    user = create_test_user(repository)

    assert repository.update_last_login(user["user_id"]) is True

    updated = repository.get_user_by_id(user["user_id"])

    assert updated["last_login_at"] is not None


def test_update_role(repository):
    user = create_test_user(repository)

    assert repository.update_role(
        user["user_id"],
        "DOMAIN_EXPERT",
    ) is True

    updated = repository.get_user_by_id(user["user_id"])

    assert updated["role"] == "DOMAIN_EXPERT"


def test_update_rejects_invalid_role(repository):
    user = create_test_user(repository)

    with pytest.raises(ValueError):
        repository.update_role(
            user["user_id"],
            "SUPER_ADMIN",
        )


def test_deactivate_and_reactivate_user(repository):
    user = create_test_user(repository)

    assert repository.set_active(
        user["user_id"],
        False,
    ) is True

    assert repository.get_user_by_id(
        user["user_id"]
    )["is_active"] is False

    assert repository.set_active(
        user["user_id"],
        True,
    ) is True

    assert repository.get_user_by_id(
        user["user_id"]
    )["is_active"] is True


def test_update_unknown_user_returns_false(repository):
    unknown_id = str(uuid.uuid4())

    assert repository.update_last_login(unknown_id) is False
    assert repository.update_role(unknown_id, "ADMIN") is False
    assert repository.set_active(unknown_id, False) is False


def test_repository_does_not_create_gdelt_database(repository):
    assert repository.database_path.name == "authentication_test.db"
    assert not repository.database_path.with_name(
        "gdelt_intelligence.db"
    ).exists()
