from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from pydantic import SecretStr

from app.core.config import settings


password_hasher = PasswordHash.recommended()

JWT_ISSUER = "supplyshield-ai"
JWT_AUDIENCE = "supplyshield-api"
SUPPORTED_JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Hash a plaintext password using the recommended Argon2id configuration."""

    if not isinstance(password, str) or not password:
        raise ValueError("A non-empty password is required.")

    if len(password) > 1024:
        raise ValueError("Password exceeds the maximum supported length.")

    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """Verify a plaintext password against its stored password hash."""

    if not isinstance(plain_password, str) or not plain_password:
        return False

    if not isinstance(hashed_password, str) or not hashed_password:
        return False

    return password_hasher.verify(plain_password, hashed_password)


def _resolve_signing_secret(
    secret: SecretStr | str | None = None,
) -> str:
    """Resolve and validate the JWT signing secret."""

    configured_secret = secret

    if configured_secret is None:
        configured_secret = settings.auth_jwt_secret

    if isinstance(configured_secret, SecretStr):
        resolved_secret = configured_secret.get_secret_value()
    elif isinstance(configured_secret, str):
        resolved_secret = configured_secret
    else:
        raise RuntimeError(
            "JWT signing secret is not configured. "
            "Set AUTH_JWT_SECRET before using authentication."
        )

    if len(resolved_secret.encode("utf-8")) < 32:
        raise ValueError(
            "JWT signing secret must contain at least 32 UTF-8 bytes."
        )

    if settings.auth_jwt_algorithm != SUPPORTED_JWT_ALGORITHM:
        raise RuntimeError(
            f"Unsupported JWT algorithm: {settings.auth_jwt_algorithm}"
        )

    return resolved_secret


def create_access_token(
    subject: str,
    *,
    secret: SecretStr | str | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed, short-lived JWT access token."""

    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("A valid token subject is required.")

    if expires_delta is None:
        expires_delta = timedelta(
            minutes=settings.auth_access_token_expire_minutes
        )

    if expires_delta.total_seconds() <= 0:
        raise ValueError("Token lifetime must be positive.")

    signing_secret = _resolve_signing_secret(secret)

    issued_at = datetime.now(timezone.utc)
    expires_at = issued_at + expires_delta

    payload: dict[str, Any] = {
        "sub": subject,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": issued_at,
        "exp": expires_at,
        "jti": str(uuid4()),
        "token_type": "access",
    }

    return jwt.encode(
        payload,
        signing_secret,
        algorithm=SUPPORTED_JWT_ALGORITHM,
    )


def decode_access_token(
    token: str,
    *,
    secret: SecretStr | str | None = None,
) -> dict[str, Any]:
    """Validate a JWT access token and return its claims."""

    if not isinstance(token, str) or not token.strip():
        raise jwt.InvalidTokenError("A valid JWT token is required.")

    signing_secret = _resolve_signing_secret(secret)

    payload = jwt.decode(
        token,
        signing_secret,
        algorithms=[SUPPORTED_JWT_ALGORITHM],
        issuer=JWT_ISSUER,
        audience=JWT_AUDIENCE,
        options={
            "require": [
                "sub",
                "iss",
                "aud",
                "iat",
                "exp",
                "jti",
                "token_type",
            ]
        },
    )

    if payload.get("token_type") != "access":
        raise jwt.InvalidTokenError("Invalid token type.")

    subject = payload.get("sub")

    if not isinstance(subject, str) or not subject.strip():
        raise jwt.InvalidTokenError("Invalid token subject.")

    return payload
