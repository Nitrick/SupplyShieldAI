import re

import httpx
from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr

from app.core.config import settings
from app.repositories.ai.provider_config_repository import (
    ProviderConfigRepository,
)
from app.services.ai.provider_transport import (
    OPENAI_COMPATIBLE,
    SUPPORTED_PROTOCOLS,
    build_provider_request,
    default_endpoint,
    default_protocol,
    extract_provider_answer,
)


class ProviderConfigService:
    """Manage encrypted, per-user AI provider configurations."""

    KNOWN_PROVIDERS = {
        "workspace",
        "openai",
        "anthropic",
        "openrouter",
        "gemini",
        "ollama",
    }

    PROVIDER_NAMES = {
        "workspace": "Workspace OpenRouter",
        "openrouter": "OpenRouter",
        "openai": "OpenAI",
        "anthropic": "Anthropic",
        "gemini": "Google Gemini",
        "ollama": "Ollama",
    }

    KEY_REQUIRED_PROVIDERS = {
        "openrouter",
        "openai",
        "anthropic",
        "gemini",
    }

    def __init__(self, repository: ProviderConfigRepository):
        self.repository = repository

        encryption_key = settings.platform_config_encryption_key
        self.cipher: Fernet | None = None
        self.previous_cipher: Fernet | None = None
        self.encryption_error: str | None = None

        if not isinstance(encryption_key, SecretStr):
            self.encryption_error = (
                "PLATFORM_CONFIG_ENCRYPTION_KEY is not configured. "
                "Start the API with run_local_api.ps1 or configure a "
                "persistent Fernet key."
            )
        else:
            try:
                self.cipher = Fernet(
                    encryption_key.get_secret_value().encode("utf-8")
                )
            except (ValueError, TypeError):
                self.encryption_error = (
                    "PLATFORM_CONFIG_ENCRYPTION_KEY is invalid."
                )

        previous_key = settings.platform_config_encryption_key_previous
        if isinstance(previous_key, SecretStr):
            try:
                self.previous_cipher = Fernet(
                    previous_key.get_secret_value().encode("utf-8")
                )
            except (ValueError, TypeError):
                # A previous key is optional. The active key remains usable
                # even when a stale fallback value is malformed.
                self.previous_cipher = None

    def _require_cipher(self) -> Fernet:
        if self.cipher is None:
            raise RuntimeError(self.encryption_error or (
                "Provider credential encryption is unavailable."
            ))

        return self.cipher

    def _encrypt(self, api_key: str) -> str:
        return self._require_cipher().encrypt(
            api_key.encode("utf-8")
        ).decode("utf-8")

    def _decrypt(self, encrypted_api_key: str) -> str:
        ciphers = [self.cipher]
        if self.previous_cipher is not None:
            ciphers.append(self.previous_cipher)

        last_error: Exception | None = None
        for cipher in ciphers:
            if cipher is None:
                continue

            try:
                return cipher.decrypt(
                    encrypted_api_key.encode("utf-8")
                ).decode("utf-8")
            except (InvalidToken, ValueError) as exc:
                last_error = exc

        if self.cipher is None:
            self._require_cipher()

        raise RuntimeError(
            "Stored provider credentials could not be decrypted. "
            "Set the active or previous platform encryption key used to "
            "save this profile."
        ) from last_error

    @staticmethod
    def _validate_api_key(api_key: str) -> str:
        """Validate credentials without exposing their contents."""

        api_key = api_key.strip()

        if not api_key:
            raise ValueError("The API key is empty.")

        if not api_key.isascii():
            raise ValueError(
                "The saved API key contains non-ASCII characters. "
                "Please enter a fresh API key copied directly "
                "from your provider."
            )

        return api_key

    @staticmethod
    def _normalise_provider(provider: str) -> str:
        value = provider.strip().lower()
        value = re.sub(r"[^a-z0-9._-]+", "-", value)
        value = value.strip("-._")

        if not value:
            raise ValueError("Enter a provider name.")

        return value[:80]

    @classmethod
    def _provider_name(
        cls,
        provider: str,
        provider_name: str | None,
    ) -> str:
        name = (provider_name or "").strip()
        if name:
            return name[:120]
        return cls.PROVIDER_NAMES.get(
            provider,
            provider.replace("-", " ").title(),
        )

    @staticmethod
    def _normalise_protocol(provider: str, protocol: str | None) -> str:
        value = (protocol or "").strip().lower()

        if provider in {"anthropic", "gemini"} and value in {
            "",
            OPENAI_COMPATIBLE,
        }:
            value = default_protocol(provider)

        if not value:
            value = default_protocol(provider)

        if value not in SUPPORTED_PROTOCOLS:
            raise ValueError("Unsupported provider protocol.")

        return value

    @staticmethod
    def _normalise_endpoint(endpoint_url: str | None) -> str | None:
        value = (endpoint_url or "").strip()
        if not value:
            return None

        if not value.startswith(("http://", "https://")):
            raise ValueError(
                "The endpoint URL must start with http:// or https://."
            )

        return value

    @classmethod
    def _public_config(cls, config: dict | None) -> dict:
        if not config:
            provider = "workspace"
            return {
                "provider": provider,
                "provider_name": cls.PROVIDER_NAMES[provider],
                "protocol": default_protocol(provider),
                "model": settings.openrouter_model.strip(),
                "endpoint_url": default_endpoint(provider),
                "has_api_key": False,
                "masked_api_key": None,
                "updated_at": None,
            }

        provider = str(config["provider"])
        return {
            "provider": provider,
            "provider_name": config.get("provider_name")
            or cls._provider_name(provider, None),
            "protocol": config.get("protocol")
            or default_protocol(provider),
            "model": config["model"],
            "endpoint_url": config.get("endpoint_url")
            or default_endpoint(provider),
            "has_api_key": bool(config.get("encrypted_api_key")),
            "masked_api_key": None,
            "updated_at": config.get("updated_at"),
        }

    def _public_config_with_mask(self, config: dict | None) -> dict:
        response = self._public_config(config)

        if config and config.get("encrypted_api_key"):
            api_key = self._decrypt(config["encrypted_api_key"])
            response["has_api_key"] = bool(api_key)
            response["masked_api_key"] = (
                f"••••••••{api_key[-4:]}" if api_key else None
            )

        return response

    def get_config(self, user_id: str) -> dict:
        return self._public_config_with_mask(
            self.repository.get_config(user_id)
        )

    def get_runtime_config(self, user_id: str) -> dict:
        config = self.repository.get_config(user_id)

        if not config:
            return {
                "provider": "workspace",
                "provider_name": self.PROVIDER_NAMES["workspace"],
                "protocol": OPENAI_COMPATIBLE,
                "model": settings.openrouter_model.strip(),
                "endpoint_url": default_endpoint("workspace"),
                "api_key": None,
            }

        encrypted_key = config.get("encrypted_api_key")

        return {
            "provider": config["provider"],
            "provider_name": config.get("provider_name")
            or self._provider_name(config["provider"], None),
            "protocol": config.get("protocol")
            or default_protocol(config["provider"]),
            "model": config["model"],
            "endpoint_url": config.get("endpoint_url")
            or default_endpoint(config["provider"]),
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
        provider_name: str | None = None,
        protocol: str | None = None,
        endpoint_url: str | None = None,
    ) -> dict:
        provider = self._normalise_provider(provider)
        existing = self.repository.get_config(user_id)
        existing_for_provider = (
            existing
            if existing and existing.get("provider") == provider
            else None
        )
        provider_name = self._provider_name(provider, provider_name)
        model = model.strip()
        protocol = self._normalise_protocol(
            provider,
            protocol or (
                existing_for_provider.get("protocol")
                if existing_for_provider
                else None
            ),
        )
        endpoint_url = self._normalise_endpoint(
            endpoint_url or (
                existing_for_provider.get("endpoint_url")
                if existing_for_provider
                else None
            )
        )

        if not model and provider != "workspace":
            raise ValueError("A model must be selected.")

        if provider == "workspace":
            model = model or settings.openrouter_model.strip()
            protocol = OPENAI_COMPATIBLE
            endpoint_url = None

        if provider not in self.KNOWN_PROVIDERS and not endpoint_url:
            raise ValueError(
                "A complete endpoint URL is required for a custom provider."
            )

        if provider == "workspace":
            encrypted_key = ""
        elif api_key and api_key.strip():
            encrypted_key = self._encrypt(
                self._validate_api_key(api_key)
            )
        elif (
            existing
            and existing["provider"] == provider
            and existing.get("encrypted_api_key")
        ):
            # None tells the repository to retain the existing encrypted key.
            encrypted_key = None
        elif provider in self.KEY_REQUIRED_PROVIDERS:
            raise ValueError(
                "An API key is required for this provider."
            )
        else:
            encrypted_key = ""

        self.repository.save_config(
            user_id=user_id,
            provider=provider,
            provider_name=provider_name,
            protocol=protocol,
            model=model,
            endpoint_url=endpoint_url,
            encrypted_api_key=encrypted_key,
        )

        return self.get_config(user_id)

    async def test_connection(
        self,
        user_id: str,
        provider: str,
        model: str,
        api_key: str | None,
        provider_name: str | None = None,
        protocol: str | None = None,
        endpoint_url: str | None = None,
    ) -> dict:
        """Test connectivity using new or previously saved credentials."""

        provider = self._normalise_provider(provider)
        model = model.strip()
        provider_name = self._provider_name(provider, provider_name)
        existing = self.repository.get_config(user_id)
        existing_for_provider = (
            existing
            if existing and existing.get("provider") == provider
            else None
        )
        protocol = self._normalise_protocol(
            provider,
            protocol or (
                existing_for_provider.get("protocol")
                if existing_for_provider
                else None
            ),
        )
        endpoint_url = self._normalise_endpoint(
            endpoint_url or (
                existing_for_provider.get("endpoint_url")
                if existing_for_provider
                else None
            )
        )

        if not model and provider != "workspace":
            raise ValueError("A model must be provided.")

        if provider == "workspace":
            workspace_key = settings.openrouter_api_key
            api_key = (
                workspace_key.get_secret_value().strip()
                if isinstance(workspace_key, SecretStr)
                else ""
            )
            model = model or settings.openrouter_model.strip()
            protocol = OPENAI_COMPATIBLE
            endpoint_url = None
            if not api_key:
                raise ValueError(
                    "Workspace OpenRouter API key is not configured."
                )
        elif api_key and api_key.strip():
            api_key = self._validate_api_key(api_key)
        else:
            if (
                existing_for_provider
                and existing_for_provider.get("encrypted_api_key")
            ):
                api_key = self._decrypt(
                    existing_for_provider["encrypted_api_key"]
                )
            elif provider in self.KEY_REQUIRED_PROVIDERS:
                raise ValueError(
                    "An API key is required for this provider."
                )
            else:
                api_key = None

        url, headers, body, params = build_provider_request(
            provider=provider,
            protocol=protocol,
            model=model,
            api_key=api_key,
            system_prompt="",
            messages=[{
                "role": "user",
                "content": "Reply with the word OK.",
            }],
            endpoint_url=endpoint_url,
            max_tokens=10,
            site_url=settings.openrouter_site_url,
            app_name=settings.openrouter_app_name,
        )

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
                request_kwargs = {
                    "headers": headers,
                    "json": body,
                }
                if params:
                    request_kwargs["params"] = params

                response = await client.post(url, **request_kwargs)
                response.raise_for_status()
                payload = response.json()

            extract_provider_answer(
                protocol=protocol,
                payload=payload,
                provider_label=provider_name,
            )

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
