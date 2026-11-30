# Research Copilot — Provider, Evidence, and Verification Record

**Last reviewed:** 29 November 2026  
**Status:** Implemented; provider/network and populated-browser verification
remain environment-dependent.

**Automated verification:** 6 focused co-pilot tests, 511 backend tests,
4 frontend tests, and a successful Angular production build. The build still
reports the repository's existing component-style budget warnings.

## Purpose

Research Copilot gives an analyst a conversational way to inspect two clearly
separated evidence scopes:

1. indexed supplier documents already accepted by Knowledge & Documents; and
2. current public article metadata returned by the GDELT DOC API.

It helps explain evidence gaps and formulate the next research question. It
does not decide risk severity, recovery feasibility, a route, a delivery date,
or whether an Agentic proposal may be approved. It cannot place an order,
dispatch a shipment, modify inventory, or contact a supplier.

## End-to-end contract

```text
Authenticated Angular user
  → POST /api/research/chat
  → resolve saved provider config for the user
  → retrieve up to six indexed document chunks (optional)
  → query GDELT public metadata (optional)
  → build an evidence-only prompt
  → call the selected model
  → return answer, model, source cards, and retrieval statuses
```

Internal sources are labelled `[I1]`, `[I2]`, and so on. Public metadata is
labelled `[P1]`, `[P2]`, and so on. The assistant is instructed to say when
evidence is missing and to distinguish an inference from a source-backed fact.
The public connector returns metadata such as title, URL, date/domain, and
country; it must not claim to have read the full article unless article text
is actually present in the supplied evidence.

## Provider and model matrix

| Request provider | Credential | Default/required model | Stored where |
| --- | --- | --- | --- |
| `workspace` | `OPENROUTER_API_KEY` in the API environment | `OPENROUTER_MODEL`, default `openai/gpt-4o-mini` | Process environment; never returned to the browser |
| `openrouter` | User key | Requested model or workspace default | Encrypted per-user record |
| `openai` | User key | Requested model or `gpt-4o-mini` | Encrypted per-user record |
| `anthropic` | User key | Required model name | Encrypted per-user record |
| `gemini` | User key | Requested Gemini model | Encrypted per-user record |
| `ollama` or a custom provider | Optional or provider-specific key | User-supplied model | Encrypted per-user record |

The chat UI loads the saved provider, protocol, endpoint and model from
`GET /api/ai/provider-config`. Custom providers can use the OpenAI-compatible,
Anthropic Messages, or Gemini Generate Content protocol.
Personal credentials saved through the Settings page are encrypted with
Fernet. The key is configured as `PLATFORM_CONFIG_ENCRYPTION_KEY`; changing it
after saving provider credentials makes those credentials unreadable. The
local PowerShell launcher creates a valid persistent key in the ignored root
`.env` when one is absent. Never commit or paste that value.

The chat UI does not accept or persist a personal key. Provider credentials are
entered through the authenticated provider settings endpoint only.

## API contracts

### `POST /api/research/chat`

Requires a bearer token when API enforcement is enabled. The request contains
`message`, optional conversation `history`, `use_uploaded_data`, and
`use_public_research`. The provider profile is resolved server-side from the
authenticated user's saved configuration.
The response contains `answer`, `model`, `sources`, and `research_status`.

`research_status.uploaded_data` is one of `not_requested`, `searched`,
`no_indexed_matches`, or `unavailable`. `research_status.public_research` is
one of `not_requested`, `searched`, `no_results`, or `unavailable`.

```json
{
  "message": "What evidence supports expedited delivery for industrial steel?",
  "history": [],
  "use_uploaded_data": true,
  "use_public_research": true
}
```

Provider/network/model failures return `503` with an actionable detail. A
provider error must not be represented as a successful answer.

### Provider configuration routes

- `GET /api/ai/provider-config` returns the current user-scoped provider,
  protocol, endpoint, model and only a boolean/masked-key indicator; it never
  returns the credential.
- `PUT /api/ai/provider-config` saves a built-in or custom provider profile and
  optionally encrypts a new key for the authenticated user.
- `POST /api/ai/provider-config/test` checks the selected provider protocol
  without saving it.

Missing `PLATFORM_CONFIG_ENCRYPTION_KEY` returns `503` for operations that
need credential encryption/decryption. This is an API configuration issue,
not a user password or model answer.

## Manual verification

1. Start the API with `D:\SupplyShieldAI\run_local_api.ps1`; verify that it
   reports the JWT and provider-encryption keys were loaded without printing
   either secret.
2. Log in and open **Settings → API Configuration**. Confirm the workspace
   model loads. If a provider key is available, test the connection and save
   it; confirm only a masked suffix is shown after saving.
3. Open **Research Copilot**. Ask with uploaded documents enabled and confirm
   an indexed document produces an `INTERNAL` source card and `[I#]` references.
4. Enable public research and ask a current supply-chain question. Confirm
   public source cards are labelled `PUBLIC`, URLs are visible, and the
   answer does not claim full article text from metadata alone.
5. Disable both sources and confirm the UI blocks submission. Remove or use an
   invalid provider key and confirm a visible `503` error rather than a fake
   answer.
6. Open Global Intelligence, Risk Management, Recovery Planning, and Agentic
   Control Centre to confirm the merge repair did not remove the existing
   deterministic workflow or human approval boundary.

## Known limitations

- The current workspace provider is OpenRouter-hosted and is not a local-only
  or zero-cost inference path. Provider pricing, quotas, and availability are
  external dependencies.
- GDELT public research is bounded metadata retrieval, not a full article
  crawler or a verified source-content ingestion stage.
- Research Copilot does not yet write a shared decision case or alter risk,
  recovery, inventory, shipment, or Agentic records.
- Ollama remains the local embedding/runtime dependency for document indexing;
  it is not an automatic chat fallback.
