"""Provider-neutral request construction for configured AI endpoints."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote


OPENAI_COMPATIBLE = "openai_compatible"
ANTHROPIC_MESSAGES = "anthropic_messages"
GEMINI_GENERATE_CONTENT = "gemini_generate_content"

SUPPORTED_PROTOCOLS = {
    OPENAI_COMPATIBLE,
    ANTHROPIC_MESSAGES,
    GEMINI_GENERATE_CONTENT,
}

DEFAULT_PROTOCOLS = {
    "workspace": OPENAI_COMPATIBLE,
    "openrouter": OPENAI_COMPATIBLE,
    "openai": OPENAI_COMPATIBLE,
    "anthropic": ANTHROPIC_MESSAGES,
    "gemini": GEMINI_GENERATE_CONTENT,
    "ollama": OPENAI_COMPATIBLE,
}

DEFAULT_ENDPOINTS = {
    "workspace": "https://openrouter.ai/api/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "{model}:generateContent"
    ),
    "ollama": "http://localhost:11434/v1/chat/completions",
}


def default_protocol(provider: str) -> str:
    return DEFAULT_PROTOCOLS.get(provider, OPENAI_COMPATIBLE)


def default_endpoint(provider: str) -> str | None:
    return DEFAULT_ENDPOINTS.get(provider)


def resolve_endpoint(
    *,
    provider: str,
    protocol: str,
    model: str,
    endpoint_url: str | None,
) -> str:
    """Resolve a configured endpoint and expand the Gemini model placeholder."""

    endpoint = (endpoint_url or default_endpoint(provider) or "").strip()

    if not endpoint:
        raise ValueError(
            "A complete endpoint URL is required for a custom provider."
        )

    if not endpoint.startswith(("http://", "https://")):
        raise ValueError(
            "The endpoint URL must start with http:// or https://."
        )

    if protocol == GEMINI_GENERATE_CONTENT and "{model}" in endpoint:
        endpoint = endpoint.replace("{model}", quote(model, safe=""))

    return endpoint


def build_provider_request(
    *,
    provider: str,
    protocol: str,
    model: str,
    api_key: str | None,
    system_prompt: str,
    messages: list[dict[str, str]],
    endpoint_url: str | None = None,
    max_tokens: int = 4000,
    site_url: str | None = None,
    app_name: str | None = None,
) -> tuple[str, dict[str, str], dict[str, Any], dict[str, str]]:
    """Build a request for OpenAI-compatible, Anthropic, or Gemini APIs."""

    if protocol not in SUPPORTED_PROTOCOLS:
        raise ValueError(
            "Unsupported provider protocol. Choose an OpenAI-compatible, "
            "Anthropic Messages, or Gemini Generate Content endpoint."
        )

    url = resolve_endpoint(
        provider=provider,
        protocol=protocol,
        model=model,
        endpoint_url=endpoint_url,
    )
    clean_key = api_key.strip() if api_key else ""

    if protocol == ANTHROPIC_MESSAGES:
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        if clean_key:
            headers["x-api-key"] = clean_key

        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [
                item for item in messages
                if item.get("role") != "system"
            ],
        }
        if system_prompt:
            body["system"] = system_prompt

        return url, headers, body, {}

    if protocol == GEMINI_GENERATE_CONTENT:
        headers = {"Content-Type": "application/json"}
        contents = [
            {
                "role": "model" if item.get("role") == "assistant" else "user",
                "parts": [{"text": item.get("content", "")}],
            }
            for item in messages
            if item.get("role") in {"user", "assistant"}
        ]
        body = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_prompt:
            body["systemInstruction"] = {
                "parts": [{"text": system_prompt}],
            }

        params = {"key": clean_key} if clean_key else {}
        return url, headers, body, params

    headers = {"Content-Type": "application/json"}
    if clean_key:
        headers["Authorization"] = f"Bearer {clean_key}"

    if provider in {"workspace", "openrouter"}:
        if site_url:
            headers["HTTP-Referer"] = site_url
        if app_name:
            headers["X-Title"] = app_name

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            *messages,
        ] if system_prompt else messages,
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }

    return url, headers, body, {}


def extract_provider_answer(
    *,
    protocol: str,
    payload: Any,
    provider_label: str,
) -> str:
    """Extract text from the supported provider response envelopes."""

    if not isinstance(payload, dict):
        raise RuntimeError(
            f"{provider_label} returned an invalid response. "
            "Try again or check the selected model."
        )

    if protocol == ANTHROPIC_MESSAGES:
        blocks = payload.get("content", [])
        answer = "\n".join(
            block.get("text", "")
            for block in blocks
            if isinstance(block, dict)
            and block.get("type") == "text"
        ) if isinstance(blocks, list) else ""
    elif protocol == GEMINI_GENERATE_CONTENT:
        candidates = payload.get("candidates", [])
        parts = []
        if isinstance(candidates, list) and candidates:
            content = candidates[0].get("content", {})
            parts = content.get("parts", []) if isinstance(content, dict) else []
        answer = "\n".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        ) if isinstance(parts, list) else ""
    else:
        choices = payload.get("choices", [])
        first_choice = choices[0] if isinstance(choices, list) and choices else None
        message = first_choice.get("message") if isinstance(first_choice, dict) else None
        answer = message.get("content") if isinstance(message, dict) else ""

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError(
            f"{provider_label} returned an empty response."
        )

    return answer.strip()
