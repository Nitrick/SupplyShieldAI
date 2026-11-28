from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.dependencies import (
    get_auth_audit_repository,
    get_authentication_service,
    get_current_user,
    get_user_repository,
    require_roles_when_enforced,
)
from app.core.security import hash_password
from app.repositories.auth.audit_repository import AuthAuditRepository
from app.repositories.auth.user_repository import (
    DuplicateEmailError,
    UserRepository,
)
from app.schemas.auth import (
    PublicUserResponse,
    CreateUserRequest,
    UpdateUserActiveRequest,
    UpdateUserRoleRequest,
    TokenResponse,
)
from app.services.auth.authentication_service import (
    AuthenticationError,
    AuthenticationConfigurationError,
    AuthenticationService,
)


router = APIRouter(tags=["Authentication"])


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    summary="Authenticate a user",
)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    auth_service: AuthenticationService = Depends(
        get_authentication_service
    ),
):
    try:
        return auth_service.authenticate(
            email=form_data.username,
            password=form_data.password,
        )

    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except AuthenticationConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Login is temporarily unavailable. Configure a valid "
                "AUTH_JWT_SECRET in the API process and restart the API."
            ),
        ) from exc


@router.get(
    "/auth/me",
    response_model=PublicUserResponse,
    summary="Get the current authenticated user",
)
def get_me(
    current_user: dict = Depends(get_current_user),
):
    return current_user


def _public_user(user: dict) -> dict:
    return {
        key: user[key]
        for key in (
            "user_id",
            "email",
            "role",
            "is_active",
            "created_at",
            "last_login_at",
        )
    }


@router.get(
    "/auth/users",
    response_model=list[PublicUserResponse],
    summary="List local users",
)
def list_users(
    _admin: dict | None = Depends(
        require_roles_when_enforced("ADMIN")
    ),
    repository: UserRepository = Depends(get_user_repository),
):
    return [_public_user(user) for user in repository.list_users()]


@router.post(
    "/auth/users",
    response_model=PublicUserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a local user",
)
def create_user(
    request: CreateUserRequest,
    admin: dict | None = Depends(
        require_roles_when_enforced("ADMIN")
    ),
    repository: UserRepository = Depends(get_user_repository),
    audit: AuthAuditRepository = Depends(get_auth_audit_repository),
):
    try:
        user = repository.create_user(
            email=request.email,
            password_hash=hash_password(request.password),
            role=request.role,
        )
    except DuplicateEmailError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if admin is not None:
        audit.record(
            actor_user_id=admin["user_id"],
            action="USER_CREATED",
            target_user_id=user["user_id"],
            details={"role": user["role"]},
        )

    return _public_user(user)


@router.patch(
    "/auth/users/{user_id}/role",
    response_model=PublicUserResponse,
    summary="Update a user's role",
)
def update_user_role(
    user_id: str,
    request: UpdateUserRoleRequest,
    admin: dict | None = Depends(
        require_roles_when_enforced("ADMIN")
    ),
    repository: UserRepository = Depends(get_user_repository),
    audit: AuthAuditRepository = Depends(get_auth_audit_repository),
):
    user = repository.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if not repository.update_role(user_id, request.role):
        raise HTTPException(status_code=404, detail="User not found.")

    updated_user = repository.get_user_by_id(user_id)
    if admin is not None:
        audit.record(
            actor_user_id=admin["user_id"],
            action="USER_ROLE_UPDATED",
            target_user_id=user_id,
            details={"from_role": user["role"], "to_role": request.role},
        )

    return _public_user(updated_user)


@router.patch(
    "/auth/users/{user_id}/active",
    response_model=PublicUserResponse,
    summary="Activate or deactivate a local user",
)
def update_user_active(
    user_id: str,
    request: UpdateUserActiveRequest,
    admin: dict | None = Depends(
        require_roles_when_enforced("ADMIN")
    ),
    repository: UserRepository = Depends(get_user_repository),
    audit: AuthAuditRepository = Depends(get_auth_audit_repository),
):
    if admin is not None and admin["user_id"] == user_id and not request.is_active:
        raise HTTPException(
            status_code=400,
            detail="An administrator cannot deactivate their own account.",
        )

    user = repository.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if not repository.set_active(user_id, request.is_active):
        raise HTTPException(status_code=404, detail="User not found.")

    updated_user = repository.get_user_by_id(user_id)
    if admin is not None:
        audit.record(
            actor_user_id=admin["user_id"],
            action="USER_ACTIVATION_UPDATED",
            target_user_id=user_id,
            details={"from_active": user["is_active"], "to_active": request.is_active},
        )

    return _public_user(updated_user)


@router.get(
    "/auth/audit",
    summary="List authentication administration audit events",
)
def list_auth_audit(
    _admin: dict | None = Depends(
        require_roles_when_enforced("ADMIN")
    ),
    limit: int = Query(default=100, ge=1, le=500),
    audit: AuthAuditRepository = Depends(get_auth_audit_repository),
):
    return {"events": audit.list_events(limit=limit)}
