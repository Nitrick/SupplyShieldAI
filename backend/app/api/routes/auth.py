from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.dependencies import (
    get_authentication_service,
    get_current_user,
)
from app.schemas.auth import (
    PublicUserResponse,
    TokenResponse,
)
from app.services.auth.authentication_service import (
    AuthenticationError,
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


@router.get(
    "/auth/me",
    response_model=PublicUserResponse,
    summary="Get the current authenticated user",
)
def get_me(
    current_user: dict = Depends(get_current_user),
):
    return current_user
