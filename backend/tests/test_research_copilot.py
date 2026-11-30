import asyncio
import sqlite3
from pathlib import Path

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from pydantic import SecretStr

from app.api.routes import provider_config as provider_config_route
from app.api.routes import research as research_route
from app.core.config import settings
from app.schemas.research import ResearchChatRequest
from app.services.ai.provider_config_service import ProviderConfigService
from app.services.ai.provider_transport import (
    GEMINI_GENERATE_CONTENT,
    build_provider_request,
    extract_provider_answer,
)
from app.repositories.ai.provider_config_repository import (
    ProviderConfigRepository,
)
from app.services.research.research_copilot_service import (
    ResearchCopilotService,
)


class FakeRetrievalService:
    def __init__(self, result=None, error=None):
        self.result = result or {"results": []}
        self.error = error

    def search(self, query: str, top_k: int):
        if self.error:
            raise self.error
        return self.result


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeAsyncClient:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def post(self, url, headers, json):
        return self.response


def test_research_chat_keeps_internal_and_public_evidence_distinct():
    service = ResearchCopilotService(
        FakeRetrievalService({
            "results": [{
                "filename": "supplier-policy.md",
                "page_number": 2,
                "content": "Expedited delivery requires supplier confirmation.",
            }]
        })
    )

    async def fake_public_articles(query):
        return [{
            "source_type": "public_research",
            "title": "Public supply signal",
            "url": "https://example.test/article",
            "excerpt": "20261129 | example.test | IN",
        }]

    async def fake_answer(**kwargs):
        prompt = kwargs["system_prompt"]
        assert "[INTERNAL SOURCE I1]" in prompt
        assert "[PUBLIC SOURCE P1]" in prompt
        return "The evidence is conditional [I1] [P1].", "test-model"

    service._public_articles = fake_public_articles
    service._generate_answer = fake_answer

    result = asyncio.run(service.chat(
        message="What is the expedited delivery position?",
        history=[],
        use_uploaded_data=True,
        use_public_research=True,
        provider="openrouter",
        api_key="test-key",
        requested_model="test-model",
    ))

    assert result["model"] == "test-model"
    assert result["research_status"] == {
        "uploaded_data": "searched",
        "public_research": (
            "metadata_only: 1 articles; full article text unavailable"
        ),
    }
    assert [source["source_type"] for source in result["sources"]] == [
        "uploaded_document",
        "public_research",
    ]


def test_research_chat_hides_retrieval_exception_details_from_status():
    service = ResearchCopilotService(
        FakeRetrievalService(error=RuntimeError("secret local path"))
    )

    async def fake_answer(**kwargs):
        return "No internal evidence was available.", "test-model"

    service._generate_answer = fake_answer

    result = asyncio.run(service.chat(
        message="What is missing?",
        history=[],
        use_uploaded_data=True,
        use_public_research=False,
        provider="openrouter",
        api_key="test-key",
        requested_model="test-model",
    ))

    assert result["research_status"]["uploaded_data"] == "unavailable"
    assert "secret local path" not in str(result["research_status"])


def test_research_provider_rejects_non_object_model_response(monkeypatch):
    service = ResearchCopilotService(FakeRetrievalService())
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: FakeAsyncClient(
            FakeResponse(["not", "an", "object"])
        ),
    )

    with pytest.raises(RuntimeError, match="invalid response"):
        asyncio.run(service._generate_answer(
            provider="openrouter",
            api_key="test-key",
            requested_model="test-model",
            system_prompt="Use only the evidence.",
            messages=[{"role": "user", "content": "Hello"}],
        ))


def test_provider_credentials_fail_with_actionable_missing_encryption_key(
    monkeypatch,
):
    monkeypatch.setattr(settings, "platform_config_encryption_key", None)
    service = ProviderConfigService(
        repository=type("EmptyRepository", (), {
            "get_config": lambda self, user_id: None,
        })()
    )

    with pytest.raises(RuntimeError, match="PLATFORM_CONFIG_ENCRYPTION_KEY"):
        service.save_config(
            user_id="user-1",
            provider="openrouter",
            model="test-model",
            api_key="test-key",
        )


def test_research_route_reuses_authenticated_saved_provider(monkeypatch):
    captured = {}

    class SavedProviderConfig:
        def get_runtime_config(self, user_id):
            assert user_id == "user-1"
            return {
                "provider": "openai",
                "model": "gpt-test",
                "api_key": "saved-key",
            }

    class CapturingCopilot:
        def __init__(self, retrieval_service):
            assert retrieval_service is not None

        async def chat(self, **kwargs):
            captured.update(kwargs)
            return {
                "answer": "grounded answer",
                "sources": [],
                "research_status": {
                    "uploaded_data": "no_indexed_matches",
                    "public_research": "not_requested",
                },
                "model": "gpt-test",
            }

    monkeypatch.setattr(
        research_route,
        "ResearchCopilotService",
        CapturingCopilot,
    )

    result = asyncio.run(research_route.research_chat(
        request=ResearchChatRequest(
            message="What is missing?",
            use_uploaded_data=True,
            use_public_research=False,
        ),
        retrieval_service=object(),
        current_user={"user_id": "user-1"},
        provider_config_service=SavedProviderConfig(),
    ))

    assert result["model"] == "gpt-test"
    assert captured["provider"] == "openai"
    assert captured["api_key"] == "saved-key"
    assert captured["requested_model"] == "gpt-test"


def test_provider_config_route_maps_encryption_failure_to_503():
    class FailingProviderConfig:
        def get_config(self, user_id):
            raise RuntimeError(
                "PLATFORM_CONFIG_ENCRYPTION_KEY is invalid."
            )

    with pytest.raises(HTTPException) as raised:
        provider_config_route.get_provider_configuration(
            current_user={"user_id": "user-1"},
            service=FailingProviderConfig(),
        )

    assert raised.value.status_code == 503
    assert "PLATFORM_CONFIG_ENCRYPTION_KEY" in str(
        raised.value.detail
    )


def test_custom_provider_is_encrypted_and_restored_per_user(monkeypatch):
    class MemoryRepository:
        def __init__(self):
            self.config = None

        def get_config(self, user_id):
            return self.config

        def save_config(self, **kwargs):
            self.config = {
                **kwargs,
                "encrypted_api_key": kwargs["encrypted_api_key"]
                or self.config.get("encrypted_api_key")
                if self.config and kwargs["encrypted_api_key"] is None
                else kwargs["encrypted_api_key"],
                "updated_at": "now",
            }
            return self.config

    repository = MemoryRepository()
    monkeypatch.setattr(
        settings,
        "platform_config_encryption_key",
        SecretStr(Fernet.generate_key().decode("ascii")),
    )
    service = ProviderConfigService(repository)

    saved = service.save_config(
        user_id="user-1",
        provider="My Gemini Gateway",
        provider_name="My Gemini Gateway",
        protocol="gemini_generate_content",
        model="gemini-2.0-flash",
        endpoint_url=(
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/{model}:generateContent"
        ),
        api_key="secret-key",
    )

    assert saved["provider"] == "my-gemini-gateway"
    assert saved["provider_name"] == "My Gemini Gateway"
    assert saved["protocol"] == "gemini_generate_content"
    assert saved["has_api_key"] is True
    assert saved["masked_api_key"].endswith("-key")
    assert repository.config["encrypted_api_key"] != "secret-key"

    runtime = service.get_runtime_config("user-1")
    assert runtime["api_key"] == "secret-key"
    assert runtime["model"] == "gemini-2.0-flash"


def test_legacy_provider_table_migrates_without_the_provider_limit(tmp_path):
    database_path = Path(tmp_path) / "authentication.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        "CREATE TABLE users (user_id TEXT PRIMARY KEY)"
    )
    connection.execute(
        """
        CREATE TABLE user_provider_configs (
            user_id TEXT PRIMARY KEY,
            provider TEXT NOT NULL CHECK (provider IN (
                'workspace', 'openai', 'anthropic', 'openrouter'
            )),
            model TEXT NOT NULL,
            encrypted_api_key TEXT,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
        """
    )
    connection.execute(
        "INSERT INTO users (user_id) VALUES (?)",
        ("user-1",),
    )
    connection.execute(
        """
        INSERT INTO user_provider_configs (
            user_id, provider, model, encrypted_api_key, updated_at
        ) VALUES (?, ?, ?, ?, ?)
        """,
        ("user-1", "openrouter", "openai/gpt-4o-mini", "cipher", "now"),
    )
    connection.commit()
    connection.close()

    repository = ProviderConfigRepository(database_path)
    config = repository.get_config("user-1")

    assert config["provider_name"] == "openrouter"
    assert config["protocol"] == "openai_compatible"
    assert config["encrypted_api_key"] == "cipher"

    repository.save_config(
        user_id="user-1",
        provider="custom-gateway",
        provider_name="Custom Gateway",
        protocol="openai_compatible",
        model="company-model",
        endpoint_url="http://localhost:9000/v1/chat/completions",
        encrypted_api_key="cipher-2",
    )

    updated = repository.get_config("user-1")
    assert updated["provider"] == "custom-gateway"
    assert updated["endpoint_url"].startswith("http://localhost:9000")


def test_gemini_transport_builds_and_parses_native_envelope():
    url, headers, body, params = build_provider_request(
        provider="gemini",
        protocol=GEMINI_GENERATE_CONTENT,
        model="gemini-2.0-flash",
        api_key="gemini-key",
        system_prompt="Use only evidence.",
        messages=[{"role": "user", "content": "Hello"}],
        endpoint_url=(
            "https://example.test/v1beta/models/"
            "{model}:generateContent"
        ),
    )

    assert url.endswith("/gemini-2.0-flash:generateContent")
    assert headers["Content-Type"] == "application/json"
    assert params == {"key": "gemini-key"}
    assert body["contents"][0]["parts"][0]["text"] == "Hello"
    assert extract_provider_answer(
        protocol=GEMINI_GENERATE_CONTENT,
        payload={
            "candidates": [{
                "content": {"parts": [{"text": "OK"}]}
            }]
        },
        provider_label="Gemini",
    ) == "OK"
