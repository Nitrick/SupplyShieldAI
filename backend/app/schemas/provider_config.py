
from typing import Literal

from pydantic import BaseModel, Field, SecretStr


ProviderProtocol = Literal[
    "openai_compatible",
    "anthropic_messages",
    "gemini_generate_content",
]


class ProviderConfigRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=80)
    provider_name: str | None = Field(default=None, max_length=120)
    protocol: ProviderProtocol | None = None
    model: str = Field(min_length=1, max_length=160)
    endpoint_url: str | None = Field(default=None, max_length=500)
    api_key: SecretStr | None = Field(default=None, max_length=4096)


class ProviderConfigResponse(BaseModel):
    provider: str
    provider_name: str
    protocol: ProviderProtocol
    model: str
    endpoint_url: str | None = None
    has_api_key: bool
    masked_api_key: str | None = None
    updated_at: str | None = None


class ProviderConnectionTestRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=80)
    provider_name: str | None = Field(default=None, max_length=120)
    protocol: ProviderProtocol | None = None
    model: str = Field(min_length=1, max_length=160)
    endpoint_url: str | None = Field(default=None, max_length=500)
    api_key: SecretStr | None = Field(default=None, max_length=4096)


class ProviderConnectionTestResponse(BaseModel):
    success: bool
    message: str
    provider: str
    model: str
