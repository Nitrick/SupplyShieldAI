
from typing import Literal

from pydantic import BaseModel, Field, SecretStr


AIProvider = Literal["workspace", "openai", "anthropic", "openrouter"]


class ProviderConfigRequest(BaseModel):
    provider: AIProvider
    model: str = Field(min_length=1, max_length=160)
    api_key: SecretStr | None = Field(default=None, max_length=4096)


class ProviderConfigResponse(BaseModel):
    provider: AIProvider
    model: str
    has_api_key: bool
    masked_api_key: str | None = None
    updated_at: str | None = None


class ProviderConnectionTestRequest(BaseModel):
    provider: AIProvider
    model: str = Field(min_length=1, max_length=160)
    api_key: SecretStr | None = Field(default=None, max_length=4096)


class ProviderConnectionTestResponse(BaseModel):
    success: bool
    message: str
    provider: AIProvider
    model: str
