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
