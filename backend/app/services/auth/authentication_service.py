from typing import Any

from app.core.config import settings
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.repositories.auth.user_repository import (
    UserRepository,
)


class AuthenticationError(Exception):
    """Raised when authentication cannot be completed."""


class AuthenticationConfigurationError(Exception):
    """Raised when the API cannot issue tokens due to bad configuration."""


class AuthenticationService:
    """Coordinate user authentication and access-token issuance."""

    # Used to perform a password verification when an email is unknown,
    # reducing timing differences that could reveal account existence.
    DUMMY_PASSWORD_HASH = hash_password(
        "SupplyShield-Dummy-Password-Not-A-Real-Account-2026!"
    )

    def __init__(
        self,
        user_repository: UserRepository,
    ):
        self.user_repository = user_repository

    @staticmethod
    def _public_user(user: dict[str, Any]) -> dict[str, Any]:
        """Return user fields safe for API responses."""

        return {
            "user_id": user["user_id"],
            "email": user["email"],
            "role": user["role"],
            "is_active": user["is_active"],
            "created_at": user["created_at"],
            "last_login_at": user["last_login_at"],
        }

    def authenticate(
        self,
        email: str,
        password: str,
    ) -> dict[str, Any]:
        """Validate credentials and issue an access token."""

        if not isinstance(password, str) or not password:
            raise AuthenticationError("Invalid email or password.")

        try:
            user = self.user_repository.get_user_by_email(email)
        except ValueError:
            raise AuthenticationError(
                "Invalid email or password."
            ) from None

        if user is None:
            verify_password(
                password,
                self.DUMMY_PASSWORD_HASH,
            )

            raise AuthenticationError("Invalid email or password.")

        password_valid = verify_password(
            password,
            user["password_hash"],
        )

        if not password_valid or not user["is_active"]:
            raise AuthenticationError("Invalid email or password.")

        # Issue the token before changing the login timestamp.
        # A missing JWT secret must not produce a false successful login record.
        try:
            access_token = create_access_token(
                subject=user["user_id"],
            )
        except (RuntimeError, ValueError) as exc:
            raise AuthenticationConfigurationError(
                "JWT signing configuration is unavailable."
            ) from exc

        if not self.user_repository.update_last_login(user["user_id"]):
            raise AuthenticationError(
                "Unable to complete authentication."
            )

        expires_in = settings.auth_access_token_expire_minutes * 60

        refreshed_user = self.user_repository.get_user_by_id(
            user["user_id"]
        )

        if refreshed_user is None or not refreshed_user["is_active"]:
            raise AuthenticationError(
                "Unable to complete authentication."
            )

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": expires_in,
            "user": self._public_user(refreshed_user),
        }

    def get_authenticated_user(
        self,
        user_id: str,
    ) -> dict[str, Any]:
        """Resolve the current active user and role from the database."""

        try:
            user = self.user_repository.get_user_by_id(user_id)
        except ValueError:
            raise AuthenticationError("Invalid authentication.") from None

        if user is None or not user["is_active"]:
            raise AuthenticationError("Invalid authentication.")

        return self._public_user(user)
