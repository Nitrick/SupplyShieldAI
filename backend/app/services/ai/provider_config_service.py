
import os

import httpx
from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr

from app.core.config import settings
from app.repositories.ai.provider_config_repository import (
    ProviderConfigRepository,
)


class ProviderConfigService:
    """Manage encrypted, per-user AI provider configurations."""

    ALLOWED_PROVIDERS = {
        "workspace",
        "openai",
        "anthropic",
        "openrouter",
    }

    def __init__(self, repository: ProviderConfigRepository):
        self.repository = repository

        encryption_key = settings.platform_config_encryption_key

        if not isinstance(encryption_key, SecretStr):
            raise RuntimeError(
                "PLATFORM_CONFIG_ENCRYPTION_KEY is not configured."
            )

        try:
            self.cipher = Fernet(
                encryption_key.get_secret_value().encode("utf-8")
            )
        except (ValueError, TypeError) as exc:
            raise RuntimeError(
                "PLATFORM_CONFIG_ENCRYPTION_KEY is invalid."
            ) from exc

    def _encrypt(self, api_key: str) -> str:
        return self.cipher.encrypt(
            api_key.encode("utf-8")
        ).decode("utf-8")

    def _decrypt(self, encrypted_api_key: str) -> str:
        try:
            return self.cipher.decrypt(
                encrypted_api_key.encode("utf-8")
            ).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise RuntimeError(
                "Stored provider credentials could not be decrypted."
            ) from exc

    def _validate_api_key(self, api_key: str) -> str:
        """Validate credentials without exposing their contents."""

        if not api_key:
            raise ValueError("The API key is empty.")

        if not api_key.isascii():
            unicode_positions = [
                index
                for index, char in enumerate(api_key)
                if ord(char) > 127
            ][:10]

            print(
                "API KEY DIAGNOSTICS:",
                {
                    "length": len(api_key),
                    "ascii": False,
                    "leading_whitespace": (
                        api_key != api_key.lstrip()
                    ),
                    "trailing_whitespace": (
                        api_key != api_key.rstrip()
                    ),
                    "unicode_positions": unicode_positions,
                },
            )

            raise ValueError(
                "The saved API key contains non-ASCII characters. "
                "Please enter a fresh API key copied directly "
                "from your provider."
            )

        api_key = api_key.strip()

        if not api_key:
            raise ValueError("The API key is empty.")

        return api_key

    def get_config(self, user_id: str) -> dict:
        config = self.repository.get_config(user_id)

        if not config:
            return {
                "provider": "workspace",
                "model": "openai/gpt-4o-mini",
                "has_api_key": False,
                "masked_api_key": None,
                "updated_at": None,
            }

        encrypted_key = config.get("encrypted_api_key")
        api_key = (
            self._decrypt(encrypted_key)
            if encrypted_key
            else None
        )

        return {
            "provider": config["provider"],
            "model": config["model"],
            "has_api_key": bool(api_key),
            "masked_api_key": (
                f"••••••••{api_key[-4:]}" if api_key else None
            ),
            "updated_at": config["updated_at"],
        }

    def get_runtime_config(self, user_id: str) -> dict:
        config = self.repository.get_config(user_id)

        if not config:
            return {
                "provider": "workspace",
                "model": os.getenv(
                    "OPENROUTER_MODEL",
                    "openai/gpt-4o-mini",
                ).strip(),
                "api_key": None,
            }

        encrypted_key = config.get("encrypted_api_key")

        return {
            "provider": config["provider"],
            "model": config["model"],
            "api_key": (
                self._decrypt(encrypted_key)
                if encrypted_key
                else None
            ),
        }

    def save_config(
        self,
        user_id: str,
        provider: str,
        model: str,
        api_key: str | None,
    ) -> dict:
        provider = provider.strip().lower()
        model = model.strip()

        if provider not in self.ALLOWED_PROVIDERS:
            raise ValueError("Unsupported AI provider.")

        if not model and provider != "workspace":
            raise ValueError("A model must be selected.")

        existing = self.repository.get_config(user_id)

        if provider == "workspace":
            model = (
                model
                or os.getenv(
                    "OPENROUTER_MODEL",
                    "openai/gpt-4o-mini",
                ).strip()
            )
            encrypted_key = ""

        elif api_key and api_key.strip():
            clean_key = self._validate_api_key(api_key)
            encrypted_key = self._encrypt(clean_key)

        else:
            if (
                not existing
                or existing["provider"] != provider
                or not existing.get("encrypted_api_key")
            ):
                raise ValueError(
                    "An API key is required for this provider."
                )

            encrypted_key = None

        self.repository.save_config(
            user_id=user_id,
            provider=provider,
            model=model,
            encrypted_api_key=encrypted_key,
        )

        return self.get_config(user_id)

    async def test_connection(
        self,
        user_id: str,
        provider: str,
        model: str,
        api_key: str | None,
    ) -> dict:
        """Test connectivity using new or previously saved credentials."""

        provider = provider.strip().lower()
        model = model.strip()

        if provider not in self.ALLOWED_PROVIDERS:
            raise ValueError("Unsupported AI provider.")

        if not model and provider != "workspace":
            raise ValueError("A model must be provided.")

        if provider == "workspace":
            api_key = os.getenv(
                "OPENROUTER_API_KEY",
                "",
            ).strip()

            model = (
                model
                or os.getenv(
                    "OPENROUTER_MODEL",
                    "openai/gpt-4o-mini",
                ).strip()
            )

            if not api_key:
                raise ValueError(
                    "Workspace OpenRouter API key is not configured."
                )

        elif api_key and api_key.strip():
            api_key = api_key.strip()

        else:
            existing = self.repository.get_config(user_id)

            if (
                not existing
                or existing.get("provider") != provider
                or not existing.get("encrypted_api_key")
            ):
                raise ValueError(
                    "An API key is required for this provider."
                )

            api_key = self._decrypt(
                existing["encrypted_api_key"]
            )

        api_key = self._validate_api_key(api_key)

        if provider in {"workspace", "openrouter"}:
            url = "https://openrouter.ai/api/v1/chat/completions"

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:4200",
                "X-Title": "SupplyShield AI",
            }

            body = {
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": "Reply with the word OK.",
                    }
                ],
                "max_tokens": 10,
            }

        elif provider == "openai":
            url = "https://api.openai.com/v1/chat/completions"

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }

            body = {
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": "Reply with the word OK.",
                    }
                ],
                "max_tokens": 10,
            }

        else:
            url = "https://api.anthropic.com/v1/messages"

            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }

            body = {
                "model": model,
                "max_tokens": 10,
                "messages": [
                    {
                        "role": "user",
                        "content": "Reply with the word OK.",
                    }
                ],
            }

        # Validate all header names and values before HTTPX receives them.
        for header_name, header_value in headers.items():
            try:
                header_name.encode("ascii")
                header_value.encode("ascii")
            except UnicodeEncodeError as exc:
                raise ValueError(
                    f"Invalid non-ASCII character in HTTP header: "
                    f"{header_name}"
                ) from exc

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    json=body,
                )
                response.raise_for_status()

            return {
                "success": True,
                "message": "Connection successful.",
                "provider": provider,
                "model": model,
            }

        except httpx.HTTPStatusError as exc:
            raise ValueError(
                f"Provider rejected the connection "
                f"(HTTP {exc.response.status_code}). "
                "Check your API key, model, provider access "
                "and usage limits."
            ) from exc

        except httpx.RequestError as exc:
            raise ValueError(
                "Could not connect to the provider. "
                "Check your network connection and try again."
            ) from exc
