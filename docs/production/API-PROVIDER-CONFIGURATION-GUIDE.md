# API Provider Configuration Guide

**Status:** Implemented for the demo branch  
**Scope:** authenticated, per-user AI provider settings

## What this page controls

Settings → API Configuration stores the provider profile used by Research
Copilot and future AI modules. A profile contains:

- provider name;
- model identifier;
- API protocol;
- optional endpoint override; and
- an encrypted API key, when the provider requires one.

The record is keyed by the authenticated user's `user_id` in
`user_provider_configs`. It is not browser storage and it is not shared with
another user. The API returns only `has_api_key` and a masked suffix.

The workspace default is server-side OpenRouter. Configure it in the API
environment with `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`; never put that
secret in the frontend or repository.

## Provider protocols

| Protocol | Request/response shape | Typical providers |
| --- | --- | --- |
| `openai_compatible` | `/chat/completions`, `messages` and `choices` | OpenRouter, OpenAI, Ollama, Groq, Together, compatible gateways |
| `anthropic_messages` | `/messages`, `content` blocks | Anthropic and compatible gateways |
| `gemini_generate_content` | `contents` and `candidates` | Google Gemini and compatible gateways |

## API routes

All routes require the authenticated user's bearer token.

### Read the current profile

```http
GET /api/ai/provider-config
```

Example response. The API key itself is never returned:

```json
{
  "provider": "custom-gateway",
  "provider_name": "My Gateway",
  "protocol": "openai_compatible",
  "model": "my-model-id",
  "endpoint_url": "https://api.example.com/v1/chat/completions",
  "has_api_key": true,
  "masked_api_key": "••••••••1234",
  "updated_at": "2026-11-30T12:00:00+00:00"
}
```

### Save a built-in provider

```http
PUT /api/ai/provider-config
Content-Type: application/json
```

```json
{
  "provider": "gemini",
  "model": "gemini-2.0-flash",
  "protocol": "gemini_generate_content",
  "api_key": "<private-key>"
}
```

The key is encrypted by the backend using the stable
`PLATFORM_CONFIG_ENCRYPTION_KEY`. Sending a blank key while keeping the same
provider retains the existing encrypted key.

### Save a custom provider

```json
{
  "provider": "My Gateway",
  "provider_name": "My Gateway",
  "protocol": "openai_compatible",
  "model": "company-model-1",
  "endpoint_url": "https://api.example.com/v1/chat/completions",
  "api_key": "<private-key>"
}
```

The provider name is normalized into a safe identifier for persistence, while
`provider_name` remains the display label. For a local Ollama endpoint, use an
OpenAI-compatible URL such as
`http://localhost:11434/v1/chat/completions`; the API key may be blank.

For a Gemini endpoint containing the model in the path, use the `{model}`
placeholder, for example:

```text
https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
```

### Test without saving

```http
POST /api/ai/provider-config/test
Content-Type: application/json
```

Use the same JSON shape as the save route. The request performs a small
provider call and returns success only when the response envelope can be
parsed. It does not persist the profile.

## Research Copilot relationship

`POST /api/research/chat` resolves the saved profile for the authenticated
user, retrieves the selected internal/public evidence, and sends the grounded
prompt using the saved provider protocol, model, endpoint, and decrypted key.
The key is held only in the API process for that request and is never returned
to Angular.

## Manual demo test

1. Start the API with the persistent JWT and Fernet settings.
2. Sign in as the demo user and open **Settings → API Configuration**.
3. Confirm the workspace OpenRouter profile loads by default.
4. Select **Google Gemini**, enter a model and key, test, and save.
5. Reload the page. Confirm Gemini, the model, endpoint/protocol state, and
   masked key state remain present.
6. Select **Custom provider**, enter a name, endpoint, protocol, model, and
   key if required. Test and save it.
7. Reload again and confirm the custom profile is restored as a custom entry.
8. Open Research Copilot and verify the response reports the configured model.
9. Confirm no API key appears in browser storage, page source, logs, or API
   response bodies.

## Security and deployment notes

- Never paste a real API key into source code, README files, screenshots, or
  chat messages.
- Keep `PLATFORM_CONFIG_ENCRYPTION_KEY` stable. The local launcher can use the
  previous backend `.env` key as a one-way migration fallback, but new saves
  always use the active project key. Remove the fallback after local profiles
  have been re-saved under the active key.
- Custom endpoints are intentionally restricted to `http://` and `https://`.
- Provider configuration is user-scoped, but the API host still needs normal
  authentication, HTTPS, access control, and secret-management controls for
  any non-local deployment.
