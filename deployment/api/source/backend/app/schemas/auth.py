from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


UserRole = Literal[
    "ADMIN",
    "ANALYST",
    "DOMAIN_EXPERT",
]


class PublicUserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str
    email: str
    role: UserRole
    is_active: bool
    created_at: str
    last_login_at: str | None


class TokenResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: Literal["bearer"]
    expires_in: int = Field(gt=0)
    user: PublicUserResponse


class CreateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=256)
    role: UserRole


class UpdateUserRoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: UserRole


class UpdateUserActiveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool
