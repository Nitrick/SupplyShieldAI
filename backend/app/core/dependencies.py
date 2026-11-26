from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError

from app.core.config import settings
from app.core.security import decode_access_token
from app.repositories.auth.user_repository import UserRepository
from app.services.auth.authentication_service import (
    AuthenticationError,
    AuthenticationService,
)


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
)


@lru_cache(maxsize=1)
def get_user_repository() -> UserRepository:
    """
    Lazily initialize and cache the authentication repository.

    Importing this module does not create the authentication database.
    """
    return UserRepository(settings.auth_database_path)


def get_authentication_service(
    repository: UserRepository = Depends(get_user_repository),
) -> AuthenticationService:
    return AuthenticationService(repository)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    auth_service: AuthenticationService = Depends(
        get_authentication_service
    ),
) -> dict:
    """
    Validate the access token and resolve the current active user.

    The database is authoritative for account status and role.
    """
    try:
        payload = decode_access_token(token)
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")

    try:
        return auth_service.get_authenticated_user(user_id)
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_roles(*allowed_roles: str):
    """
    Create a dependency that permits only the specified current roles.
    """
    normalized_roles = frozenset(
        role.strip().upper()
        for role in allowed_roles
        if role and role.strip()
    )

    if not normalized_roles:
        raise ValueError("At least one allowed role must be provided.")

    def role_checker(
        current_user: dict = Depends(get_current_user),
    ) -> dict:
        if current_user["role"] not in normalized_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )

        return current_user

    return role_checker
