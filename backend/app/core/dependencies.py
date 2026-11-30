from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError

from app.core.config import settings
from app.core.security import decode_access_token
from app.repositories.auth.user_repository import UserRepository
from app.repositories.auth.audit_repository import AuthAuditRepository
from app.services.auth.authentication_service import (
    AuthenticationError,
    AuthenticationService,
)
from app.repositories.ai.provider_config_repository import (
    ProviderConfigRepository,
)
from app.services.ai.provider_config_service import (
    ProviderConfigService,
)

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
)

oauth2_optional_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error=False,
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


@lru_cache(maxsize=1)
def get_auth_audit_repository() -> AuthAuditRepository:
    return AuthAuditRepository(settings.auth_database_path)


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


def get_current_user_when_enforced(
    token: str | None = Depends(oauth2_optional_scheme),
    auth_service: AuthenticationService = Depends(
        get_authentication_service
    ),
) -> dict | None:
    """Resolve a user for business routes when API enforcement is enabled.

    The switch exists only to keep focused legacy route tests isolated. The
    application default is enabled, so a normal runtime always requires a
    valid bearer token for business routes.
    """
    if not settings.auth_enforcement_enabled:
        return None

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required for this resource.",
            headers={"WWW-Authenticate": "Bearer"},
        )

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


def require_roles_when_enforced(*allowed_roles: str):
    """Require one of the roles when business API enforcement is enabled."""
    normalized_roles = frozenset(
        role.strip().upper()
        for role in allowed_roles
        if role and role.strip()
    )

    if not normalized_roles:
        raise ValueError("At least one allowed role must be provided.")

    def role_checker(
        current_user: dict | None = Depends(
            get_current_user_when_enforced
        ),
    ) -> dict | None:
        if not settings.auth_enforcement_enabled:
            return None

        if current_user is None or current_user["role"] not in normalized_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )

        return current_user

    return role_checker


@lru_cache(maxsize=1)
def get_provider_config_repository() -> ProviderConfigRepository:
    """Use the authentication database for per-user provider settings."""
    return ProviderConfigRepository(settings.auth_database_path)


def get_provider_config_service(
    repository: ProviderConfigRepository = Depends(
        get_provider_config_repository
    ),
) -> ProviderConfigService:
    return ProviderConfigService(repository)
