from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.security import (
    JWT_AUDIENCE,
    JWT_ISSUER,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.core.config import settings


TEST_SECRET = "supplyshield-test-secret-for-unit-tests-2026"


def test_hash_password_uses_argon2id():
    password_hash = hash_password("Strong-Test-Password-123!")

    assert password_hash.startswith("$argon2id$")
    assert password_hash != "Strong-Test-Password-123!"


def test_verify_password_accepts_correct_password():
    password_hash = hash_password("Strong-Test-Password-123!")

    assert verify_password(
        "Strong-Test-Password-123!",
        password_hash,
    ) is True


def test_verify_password_rejects_incorrect_password():
    password_hash = hash_password("Strong-Test-Password-123!")

    assert verify_password(
        "Incorrect-Password",
        password_hash,
    ) is False


def test_hash_password_rejects_empty_password():
    with pytest.raises(ValueError):
        hash_password("")


def test_verify_password_rejects_empty_values():
    assert verify_password("", "some-hash") is False
    assert verify_password("some-password", "") is False


def test_create_and_decode_access_token():
    token = create_access_token(
        "user-123",
        secret=TEST_SECRET,
    )

    payload = decode_access_token(
        token,
        secret=TEST_SECRET,
    )

    assert payload["sub"] == "user-123"
    assert payload["iss"] == JWT_ISSUER
    assert payload["aud"] == JWT_AUDIENCE
    assert payload["token_type"] == "access"
    assert payload["jti"]


def test_token_creation_requires_signing_secret(monkeypatch):
    # The local project .env is intentionally loaded by runtime settings, so
    # isolate this contract test from a developer's configured secret.
    monkeypatch.setattr(settings, "auth_jwt_secret", None)

    with pytest.raises(RuntimeError):
        create_access_token("user-123")


def test_token_creation_rejects_weak_secret():
    with pytest.raises(ValueError):
        create_access_token(
            "user-123",
            secret="too-short",
        )


def test_token_creation_rejects_blank_subject():
    with pytest.raises(ValueError):
        create_access_token(
            " ",
            secret=TEST_SECRET,
        )


def test_token_creation_rejects_non_positive_lifetime():
    with pytest.raises(ValueError):
        create_access_token(
            "user-123",
            secret=TEST_SECRET,
            expires_delta=timedelta(seconds=0),
        )


def test_decode_rejects_invalid_signature():
    token = create_access_token(
        "user-123",
        secret=TEST_SECRET,
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            token,
            secret="different-test-secret-with-32-bytes-minimum",
        )


def test_decode_rejects_expired_token():
    now = datetime.now(timezone.utc)

    expired_payload = {
        "sub": "user-123",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now - timedelta(minutes=10),
        "exp": now - timedelta(minutes=5),
        "jti": "expired-test-token",
        "token_type": "access",
    }

    token = jwt.encode(
        expired_payload,
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(
            token,
            secret=TEST_SECRET,
        )


def test_decode_rejects_wrong_token_type():
    payload = {
        "sub": "user-123",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "jti": "wrong-token-type",
        "token_type": "refresh",
    }

    token = jwt.encode(
        payload,
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            token,
            secret=TEST_SECRET,
        )


def test_decode_rejects_wrong_audience():
    payload = {
        "sub": "user-123",
        "iss": JWT_ISSUER,
        "aud": "another-application",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "jti": "wrong-audience",
        "token_type": "access",
    }

    token = jwt.encode(
        payload,
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(
            token,
            secret=TEST_SECRET,
        )
