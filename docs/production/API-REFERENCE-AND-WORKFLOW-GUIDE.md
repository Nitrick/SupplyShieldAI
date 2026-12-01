# SupplyShield AI API Reference and Workflow Guide

**Last reviewed:** 2026-11-30
**API version:** application version `1.0.0`  
**Scope:** 67 application routes currently registered in `backend/app/main.py`.

This guide describes the current FastAPI implementation. It is intended for
frontend developers, API consumers, testers, and teammates maintaining the
workflow. The running OpenAPI page at `/docs` remains the executable contract;
update this guide whenever a route, schema, role rule, or workflow changes.

## 1. Start here

### Local URLs

| Purpose | Address |
| --- | --- |
| API origin | `http://127.0.0.1:8001` |
| API base path | `http://127.0.0.1:8001/api` |
| Swagger UI | `http://127.0.0.1:8001/docs` |
| OpenAPI JSON | `http://127.0.0.1:8001/openapi.json` |
| Angular frontend | `http://localhost:4200` |

The Angular client uses relative `/api` requests in
`frontend/src/app/core/config/api-config.ts`; the development proxy in
`frontend/proxy.conf.json` forwards them to `http://127.0.0.1:8001`.

### Start or restart the API with authentication configured

The project has a root `.env` file, ignored by Git, with a local JWT signing
key and a persistent Fernet key for encrypted AI provider credentials. The
repository settings load backend configuration by absolute project path, and
the startup script overrides stale values inherited from another shell. If
either key is absent or invalid, it creates and persists a new random value
before starting. The script also accepts `-InitializeOnly` when the keys need
to be created without starting Uvicorn.

Stop the existing API with **Ctrl+C** in its terminal, open PowerShell, and
run:

```powershell
Set-Location D:\SupplyShieldAI
.\run_local_api.ps1
```

The script starts a stable single API process by default. Use
`.\run_local_api.ps1 -Reload` only when file-watch reload is needed; on some
Windows/Python combinations the Uvicorn reloader child process cannot spawn,
while the normal API process remains reliable.

Keep the generated `.env` file for later restarts; it is local-only and
gitignored. Do not paste the key into screenshots, tickets, or chat. Replacing
the key invalidates previously issued tokens. For a manual Uvicorn launch,
start from the project root and remove any stale shell override first:

```powershell
Set-Location D:\SupplyShieldAI
Remove-Item Env:AUTH_JWT_SECRET -ErrorAction SilentlyContinue
$env:PYTHONPATH = "D:\SupplyShieldAI\backend"
& "D:\SupplyShieldAI\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Setting `AUTH_JWT_SECRET` for the separate `create_local_user.py` process does
not configure an already-running Uvicorn process. The user-creation script
writes the local SQLite account and does not issue a token, so it can succeed
even when API token signing is not configured.

The account-creation output in the supplied screenshot points to the expected
database, `data/application/authentication.db`. That proves the account was
written to the configured local database; it does not prove that the running
API has the matching token-signing configuration.

### Login and use a bearer token

`POST /api/auth/login` follows OAuth2 password form conventions. It requires
`application/x-www-form-urlencoded` fields named `username` and `password`;
`username` contains the account email. A JSON body with `email` is not accepted.

```powershell
curl.exe -X POST "http://127.0.0.1:8001/api/auth/login" `
  -H "Content-Type: application/x-www-form-urlencoded" `
  --data-urlencode "username=<email>" `
  --data-urlencode "password=<password>"
```

On success the response includes `access_token`, `token_type` (`bearer`),
`expires_in` (seconds), and a safe public user object. Use the returned token
for protected routes:

```powershell
curl.exe "http://127.0.0.1:8001/api/auth/me" `
  -H "Authorization: Bearer <access_token>"
```

For a protected POST, include both the JSON content type and the bearer token:

```powershell
curl.exe -X POST "http://127.0.0.1:8001/api/recovery/evaluate" `
  -H "Authorization: Bearer <access_token>" `
  -H "Content-Type: application/json" `
  --data-raw '{"material_name":"Industrial Steel","requested_quantity":150,"unit":"kg","destination_region":"India","required_by_days":6}'
```

## 2. Authentication, roles, and common responses

Business API routers require an active user and a signed bearer token while
`AUTH_ENFORCEMENT_ENABLED` is enabled (the default). The public routes are the
health routes, login, and `/`. `GET /api/auth/me` and all business routes
require a token.

| Role | Intended use |
| --- | --- |
| `ADMIN` | All ordinary business functions plus local user administration and audit access. |
| `ANALYST` | Read and run business workflows; cannot administer users or decide Agentic proposals. |
| `DOMAIN_EXPERT` | Business workflows and human review/decision of Agentic proposals; cannot administer users unless also assigned `ADMIN`. |

`GET/POST /api/auth/users`, the user role/active PATCH routes, and
`GET /api/auth/audit` require `ADMIN`. Agentic approval/decline requires
`ADMIN` or `DOMAIN_EXPERT`; deleting an Agentic trace requires `ADMIN`.
All other protected routes currently require an
active authenticated user, with no additional route-level role restriction.

Common response meanings:

| Status | Meaning in this application |
| --- | --- |
| `200` | Read or operation completed. |
| `201` | A new record (for example, a user or Agentic run) was created. |
| `400` | A supplied value or requested operation is invalid. |
| `401` | Missing/invalid/expired token, inactive account, or invalid login credentials. |
| `403` | Token is valid, but the current role is not allowed. |
| `404` | Requested entity or configured local input was not found. |
| `409` | Duplicate user or a state transition that conflicts with current state. |
| `422` | FastAPI/Pydantic rejected required fields, types, bounds, or body format. |
| `503` | A required local service or configuration is unavailable. |

Validation errors normally return a JSON object with `detail`; request-model
validation returns a list of field errors under `detail`. Do not treat every
`500` as a bad password: inspect the API terminal and use the setup checks in
Section 9.

## 3. Workflow map

```mermaid
flowchart TD
  A[Sign in] --> B[Bearer token]
  B --> C[Operational model / suppliers / inventory]
  B --> D[GDELT events and articles]
  D --> E[Classified and relevance-assessed articles]
  E --> F[Fetch content and assess quality/context]
  F --> G[Extract disruption incidents]
  G --> H[Correlate incidents with operational entities]
  C --> H
  B --> I[Upload supplier evidence]
  I --> J[Chunk and index]
  J --> K[Search source evidence]
  K --> L[Deterministic recovery evaluation]
  H --> L
  L --> M[Agentic trace and recommendation]
  M --> N[Human approval or rejection]
  B --> O[Dashboard summaries]
```

There are two related evidence paths and one controlled handoff today:

1. **External signal to operational correlation:** GDELT event/article data is
   processed into incidents; `/api/incident-risks` correlates persisted
   incidents with the local operational supply-chain model. Current risk
   assessment records preserve correlation evidence; they do not yet claim a
   validated probability or business exposure score.
2. **Supplier document to recovery decision:** supplier documents are uploaded,
   chunked and indexed; recovery evaluation reads indexed supplier evidence
   against a structured scenario and deterministic policy rules.
3. **Joined decision case:** a persisted incident-risk assessment can now be
   carried into Recovery Planning and resolved by Agentic Control Centre. The
   Agentic service loads the GDELT incident and the operational assessment by
   ID, then adds the indexed supplier-policy evaluation to the same trace. It
   does not fill recovery quantities, dates, routes, feasibility, or a severity
   score. Missing or inconsistent upstream records are visible and approval is
   blocked until the combined case is ready for human review.

The Agentic API stores a trace around the recovery evaluator, prepares
recommendations, and pauses for human approval. It does not execute supplier,
purchasing, dispatch, or routing actions. `/api/risks` is the older risk-list
API; it is separate from `/api/incident-risks` persisted correlations.

## 4. Route catalogue

`Bearer` in the access column means `Authorization: Bearer <access_token>` is
required. Query examples show optional fields only where useful; omit optional
filters when not needed. The API accepts query parameters in the URL.

### Health and service discovery

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `GET /api/health` | Public | None | Process liveness and request ID. `GET http://127.0.0.1:8001/api/health` |
| `GET /api/health/ready` | Public | None | Checks the document SQLite database and vector-store directory. `GET http://127.0.0.1:8001/api/health/ready` |
| `GET /` | Public | None | Root identity and link to API docs. `GET http://127.0.0.1:8001/` |

Readiness currently checks RAG storage dependencies; it does **not** verify the
JWT signing key. Use the login response and the API process configuration to
diagnose authentication setup.

### Authentication and administrator lifecycle

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `POST /api/auth/login` | Public | Form fields: `username` (email), `password`; URL-encoded | Verify credentials and issue an access token. `POST /api/auth/login` with `username=<email>&password=<password>` |
| `GET /api/auth/me` | Bearer | None | Resolve the current active account and its current database role. `GET /api/auth/me` |
| `GET /api/auth/users` | Bearer, ADMIN | None | List safe public user records. `GET /api/auth/users` |
| `POST /api/auth/users` | Bearer, ADMIN | JSON `email`, `password`, `role` | Create a local user; email 3–320 chars, password 12–256 chars, role one of `ADMIN`, `ANALYST`, `DOMAIN_EXPERT`. `POST /api/auth/users` with the example body in Section 5. |
| `PATCH /api/auth/users/{user_id}/role` | Bearer, ADMIN | Path `user_id`; JSON `role` | Change an account role and append an audit event. `PATCH /api/auth/users/<id>/role` with `{"role":"DOMAIN_EXPERT"}` |
| `PATCH /api/auth/users/{user_id}/active` | Bearer, ADMIN | Path `user_id`; JSON boolean `is_active` | Activate/deactivate a user and append an audit event; the current admin cannot deactivate their own account. `PATCH /api/auth/users/<id>/active` with `{"is_active":false}` |
| `GET /api/auth/audit` | Bearer, ADMIN | Query `limit`: 1–500, default 100 | Return recent user lifecycle audit events. `GET /api/auth/audit?limit=25` |

### Dashboard and risk views

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `GET /api/dashboard/summary` | Bearer | None | Load the executive dashboard aggregate. `GET /api/dashboard/summary` |
| `GET /api/risks` | Bearer | None | Read the existing risk-management list. This is not the incident correlation assessment endpoint. `GET /api/risks` |
| `GET /api/risks/{risk_id}` | Bearer | Path `risk_id` | Read one existing risk item; returns 404 if missing. `GET /api/risks/<risk-id>` |

### Operational supply-chain model

These endpoints read the configured local operational JSON model. They do not
connect to an ERP or live supplier feed. The summary reports its source,
validation, counts, hash and record freshness. `refresh=true` reloads the file;
it does not change business records.

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `GET /api/operations/summary` | Bearer | Query `refresh` boolean, default `false` | Load the model snapshot, validation and summaries. `GET /api/operations/summary?refresh=true` |
| `POST /api/operations/refresh` | Bearer | None | Explicitly reload and summarize the configured file. `POST /api/operations/refresh` |
| `GET /api/operations/suppliers` | Bearer | Optional query `status` | List suppliers; status filter is case-insensitive. `GET /api/operations/suppliers?status=active` |
| `GET /api/operations/inventory` | Bearer | Optional `product_id`, `location_id`; boolean `low_stock_only` default `false` | Filter inventory positions. `GET /api/operations/inventory?low_stock_only=true` |
| `GET /api/operations/shipments` | Bearer | Optional query `status` | List/filter shipments. Each row includes route/transport fields when recorded, planned/estimated dates, transit days, schedule variance, and `ROUTE_NOT_RECORDED` when route metadata is absent. `GET /api/operations/shipments?status=delayed` |
| `GET /api/operations/purchase-orders` | Bearer | Optional query `status` | List/filter purchase orders. `GET /api/operations/purchase-orders?status=open` |

### Knowledge documents, chunks, index, and retrieval

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `POST /api/documents/upload` | Bearer | Multipart file field named `file` | Store a supported supplier file and extract text. `curl.exe -X POST .../api/documents/upload -H "Authorization: Bearer <token>" -F "file=@supplier-policy.pdf"` |
| `GET /api/documents` | Bearer | None | Load the source register and document counts. `GET /api/documents` |
| `GET /api/documents/{document_id}` | Bearer | Path `document_id` | Read document metadata/status. `GET /api/documents/<document-id>` |
| `POST /api/documents/{document_id}/chunk` | Bearer | Path `document_id` | Split extracted text and persist chunks. `POST /api/documents/<document-id>/chunk` |
| `GET /api/documents/{document_id}/chunks` | Bearer | Path `document_id` | Inspect persisted chunks. `GET /api/documents/<document-id>/chunks` |
| `GET /api/documents/{document_id}/index/reconciliation` | Bearer | Path `document_id` | Compare SQLite chunk IDs with Chroma vector IDs; read-only drift report. `GET /api/documents/<document-id>/index/reconciliation` |
| `POST /api/documents/{document_id}/index` | Bearer | Path `document_id` | Embed persisted chunks and synchronize document-scoped Chroma vectors. Requires chunks and a working configured embedding service. `POST /api/documents/<document-id>/index` |
| `GET /api/documents/index/status` | Bearer | None | Read total vector count, vector database and embedding model. `GET /api/documents/index/status` |
| `POST /api/documents/search` | Bearer | JSON `query` (1–2,000 chars), optional `top_k` (1–20, default 5), optional `document_id` | Retrieve indexed source chunks with provenance. Search is evidence retrieval; similarity is not a risk or feasibility score. `POST /api/documents/search` with the example body in Section 5. |

Uploads accept `.pdf`, `.docx`, `.txt`, and `.md` files up to 20 MB. The
multipart field name must be `file`; empty files, unsupported extensions, and
files with no readable extracted text are rejected.

The expected lifecycle is upload → chunk → inspect chunks → index → reconcile
or read status → search. SQLite is authoritative for lifecycle status;
retrieval excludes documents that are not `INDEXED`.

### GDELT signals and article pipeline

The GDELT routes below operate on the configured local GDELT SQLite dataset.
`POST /api/gdelt/live/ingest` is the bounded operator-triggered live source
adapter: it reads the official GDELT 2.0 manifest, downloads one current
events export, verifies its checksum, persists provenance, and then leaves the
existing explicit processing stages unchanged. `POST /api/gdelt/ingest`
imports the configured local CSV. Article fetching is a separate network
action against article URLs already in the local data and may fail per source.
Local ingestion writes in 1,000-row SQLite batches and is idempotent by event
ID. If another ingestion is already running, the API returns `409 Conflict`;
the operator should wait for the existing run rather than click again.

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `GET /api/gdelt/summary` | Bearer | None | Aggregate event, classification, article and relevance counts. `GET /api/gdelt/summary` |
| `GET /api/gdelt/pipeline/summary` | Bearer | None | Read-only counts/status for each persisted pipeline stage and rule versions; does not run processing. `GET /api/gdelt/pipeline/summary` |
| `GET /api/gdelt/live/status` | Bearer | None | Read live-provider metadata and the latest persisted sync result without a network request. `GET /api/gdelt/live/status` |
| `POST /api/gdelt/live/ingest` | Bearer | None | Download one current public GDELT 2.0 events export, verify the manifest checksum, ingest 61-column rows into the local database, and persist source provenance/failure state. `POST /api/gdelt/live/ingest` |
| `GET /api/gdelt/events` | Bearer | `limit` 1–500 default 100; `offset` ≥0 default 0; optional `event_code`, two-letter `action_country`, `classification`, `from_date`, `to_date` | Page/filter raw classified GDELT events. Dates use `YYYYMMDD`; parent event codes also match child codes. Classification: `POTENTIAL_SIGNAL`, `NEEDS_REVIEW`, `IRRELEVANT`. `GET /api/gdelt/events?limit=20&action_country=IN&from_date=20261101` |
| `GET /api/gdelt/articles` | Bearer | `limit` 1–500 default 100; `offset` ≥0 default 0; optional `classification` | Browse aggregated articles. `GET /api/gdelt/articles?limit=25&classification=POTENTIAL_SIGNAL` |
| `GET /api/gdelt/relevance` | Bearer | `limit` 1–500 default 100; `offset` ≥0 default 0; optional `status` | Read persisted article relevance; status is `POTENTIAL_RELEVANCE`, `INSUFFICIENT_EVIDENCE`, or `NOT_SUPPLY_CHAIN_RELEVANT`. `GET /api/gdelt/relevance?status=INSUFFICIENT_EVIDENCE` |
| `POST /api/gdelt/ingest` | Bearer | None | Import the configured GDELT CSV into SQLite in batched, idempotent writes. Returns `409` when another ingestion is already active. `POST /api/gdelt/ingest` |
| `POST /api/gdelt/classify` | Bearer | None | Run deterministic event classification for stored events. `POST /api/gdelt/classify` |
| `POST /api/gdelt/assess` | Bearer | None | Assess article relevance using current event classifications. `POST /api/gdelt/assess` |
| `POST /api/gdelt/articles/fetch` | Bearer | `limit` 1–100 default 25; boolean `retry_failed` default `false` | Fetch/extract article pages for stored article URLs. `POST /api/gdelt/articles/fetch?limit=10&retry_failed=true` |
| `GET /api/gdelt/articles/content/summary` | Bearer | None | Count fetched, pending and failed article-content records. `GET /api/gdelt/articles/content/summary` |
| `GET /api/gdelt/articles/content/records` | Bearer | `limit` 1–100 default 25; `offset` ≥0 default 0; optional `status` (`FETCHED`, `HTTP_ERROR`, `FETCH_FAILED`, `EXTRACTION_FAILED`, `PENDING`) | Inspect persisted fetch outcomes. `GET /api/gdelt/articles/content/records?status=FETCHED&limit=10` |
| `GET /api/gdelt/articles/quality` | Bearer | `limit` 1–100 default 25; `offset` ≥0 default 0; optional `quality_status` (`ACCEPTABLE`, `REVIEW_REQUIRED`, `LOW_QUALITY_CONTENT`) and `quality_version` | Read latest persisted content-quality assessment for each article; does not recalculate. `GET /api/gdelt/articles/quality?quality_status=REVIEW_REQUIRED` |
| `GET /api/gdelt/articles/{article_id}/quality` | Bearer | Integer path `article_id` | Read persisted quality history for one article. `GET /api/gdelt/articles/42/quality` |
| `GET /api/gdelt/articles/{article_id}/content` | Bearer | Integer path `article_id` | Read extracted page content and fetch metadata. `GET /api/gdelt/articles/42/content` |
| `POST /api/gdelt/articles/analyze` | Bearer | Query `limit` 1–500 default 100 | Analyze a batch of article context using current deterministic rules. `POST /api/gdelt/articles/analyze?limit=50` |
| `POST /api/gdelt/articles/analyze/targeted` | Bearer | One or more repeated integer query keys `article_ids` | Analyze selected articles. Example: `POST /api/gdelt/articles/analyze/targeted?article_ids=42&article_ids=43` |
| `GET /api/gdelt/articles/context/summary` | Bearer | None | Count persisted context-analysis states. `GET /api/gdelt/articles/context/summary` |
| `GET /api/gdelt/articles/context` | Bearer | `limit` 1–500 default 100; `offset` ≥0 default 0; optional `status` (`POTENTIAL_SUPPLY_CHAIN_RELEVANCE`, `INSUFFICIENT_CONTEXT`, `NOT_SUPPLY_CHAIN_RELEVANT`) | Inspect context-analysis records. `GET /api/gdelt/articles/context?status=POTENTIAL_SUPPLY_CHAIN_RELEVANCE` |
| `POST /api/gdelt/incidents/extract` | Bearer | Required integer query `article_id` ≥1 | Run the incident pipeline for one eligible fetched article. Idempotent for unchanged content and rule versions. `POST /api/gdelt/incidents/extract?article_id=42` |
| `POST /api/gdelt/incidents/extract/batch` | Bearer | `limit` 1–100 default 50 | Extract incidents from currently eligible articles; does not ingest or fetch articles. `POST /api/gdelt/incidents/extract/batch?limit=20` |
| `GET /api/gdelt/incidents/summary` | Bearer | None | Read persisted incident totals. `GET /api/gdelt/incidents/summary` |
| `GET /api/gdelt/incidents/runs` | Bearer | Optional `article_id` ≥1; `limit` 1–500 default 50; `offset` ≥0 default 0 | Inspect extraction run history. `GET /api/gdelt/incidents/runs?article_id=42` |
| `GET /api/gdelt/incidents` | Bearer | `limit` 1–500 default 50; `offset` ≥0 default 0; optional `incident_type`, two-letter `event_country` | Browse/filter extracted incidents. `GET /api/gdelt/incidents?event_country=IN&limit=20` |
| `GET /api/gdelt/incidents/{incident_id}` | Bearer | Path `incident_id` | Read one incident, source/evidence excerpts, and the persisted content-quality/supply-chain-impact assessment that allowed or prevented incident persistence. `GET /api/gdelt/incidents/<incident-id>` |

Typical processing order: inspect live status → optionally sync one live export
or run local ingest → classify → assess relevance → fetch article content →
analyze context → extract incidents/impact validation → review incidents and
run records → run incident-risk assessment. Each action is explicit;
summary/list/status GETs are read-only and do not trigger the next stage.

### Operational incident-risk correlation

This module correlates persisted GDELT incidents with the local operations
model. It is separate from document-RAG recovery evaluation.

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `POST /api/incident-risks/assessments/run` | Bearer | JSON: optional `page_size` 1–500 (default 100), `max_incidents` ≥0, `as_of` datetime, `max_inventory_age_days` ≥0 | Correlate persisted incidents against operational entities and persist evidence assessments. Does not ingest GDELT, fetch pages, or extract incidents. `POST /api/incident-risks/assessments/run` with `{}` or the Section 5 body. |
| `GET /api/incident-risks/assessments` | Bearer | `limit` 1–500 default 100; `offset` ≥0; optional `incident_id`, `entity_type`, `entity_id`, `risk_severity`, `assessment_status` | Read and filter saved assessments. `GET /api/incident-risks/assessments?limit=25&risk_severity=HIGH` |
| `GET /api/incident-risks/assessments/{assessment_id}` | Bearer | Path `assessment_id` | Read one persisted assessment. `GET /api/incident-risks/assessments/<assessment-id>` |
| `GET /api/incident-risks/summary` | Bearer | None | Read assessment/correlation totals. `GET /api/incident-risks/summary` |

Filter values are applied to stored assessment fields. Use values returned by
the API for `entity_type`, `risk_severity`, and `assessment_status`; this route
does not currently publish a fixed enumeration for them.

### Research Copilot and AI provider configuration

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `GET /api/ai/provider-config` | Bearer | None | Read the authenticated user's provider, protocol, endpoint, model and masked-key state. The credential itself is never returned. `GET /api/ai/provider-config` |
| `PUT /api/ai/provider-config` | Bearer | JSON `provider` (built-in or custom), `protocol` (`openai_compatible`, `anthropic_messages`, or `gemini_generate_content`), required `model`, optional `provider_name`, `endpoint_url`, and `api_key` | Save a user-scoped provider profile. A personal key is encrypted with the persistent `PLATFORM_CONFIG_ENCRYPTION_KEY`; workspace configuration uses the backend OpenRouter environment. `PUT /api/ai/provider-config` with `{"provider":"gemini","protocol":"gemini_generate_content","model":"gemini-2.0-flash","api_key":"<private-key>"}` |
| `POST /api/ai/provider-config/test` | Bearer | Same provider/protocol/model/endpoint/key body as the save route | Test provider access and response parsing without saving the configuration. `POST /api/ai/provider-config/test` with the provider guide body |
| `POST /api/research/chat` | Bearer | JSON `message` (2–8000), optional `history` (max 20), and booleans `use_uploaded_data` and `use_public_research` | Resolve the authenticated user's saved provider profile, retrieve up to six indexed document chunks and/or bounded GDELT public metadata, then ask the selected model for an evidence-grounded answer. `POST /api/research/chat` with the Section 5 body |

`workspace` resolves to the process environment `OPENROUTER_API_KEY` and
`OPENROUTER_MODEL` (default `openai/gpt-4o-mini`). Built-in Gemini and
personal-provider profiles use the saved encrypted user key. Ollama and custom
profiles can omit a key when the endpoint does not require one. Personal keys
are never returned to the frontend. A missing/invalid provider-encryption key
returns `503`; an upstream provider/network/model failure also returns `503`.

Research responses contain `answer`, `model`, `sources`, and
`research_status`. Uploaded-document sources are internal `[I#]` evidence and
public GDELT metadata sources are `[P#]` evidence. GDELT results do not prove
that the full article was read. Research Copilot is explanatory only: it does
not write risk/recovery/operations records or bypass deterministic business
rules and human approval.

### Recovery planning and Agentic review

| Method and path | Access | Parameters | Purpose and example request |
| --- | --- | --- | --- |
| `GET /api/recovery/strategies` | Bearer | None | List the existing recovery strategies. `GET /api/recovery/strategies` |
| `POST /api/recovery/simulate` | Bearer | JSON `scenario_id`; currently only `SCN-004` | Run the existing synthetic demo simulator. It is separate from evidence-backed recovery evaluation. `POST /api/recovery/simulate` with `{"scenario_id":"SCN-004"}` |
| `POST /api/recovery/evaluate` | Bearer | JSON `RecoveryScenario` (Section 5) | Evaluate indexed supplier evidence with deterministic constraints; returns separate standard and expedited outcomes, evidence coverage and references. `POST /api/recovery/evaluate` with the Section 5 scenario body. |
| `POST /api/agentic/runs` | Bearer | JSON `goal` plus nested `scenario`; optional `decision_context` with persisted incident/assessment/correlation IDs, matched entity name/rule/strength/explanation/evidence count, assessment status, exposure level, and risk severity | Resolve the persisted GDELT incident and operational assessment, combine them with indexed supplier-policy evidence, persist the Agentic trace, and wait for human review. Does not take external action. `POST /api/agentic/runs` with the Section 5 body. |
| `GET /api/agentic/runs` | Bearer | None | List stored run traces. `GET /api/agentic/runs` |
| `GET /api/agentic/runs/{run_id}` | Bearer | Path `run_id` | Read one trace and evaluation. `GET /api/agentic/runs/<run-id>` |
| `DELETE /api/agentic/runs/{run_id}` | Bearer, ADMIN | Path `run_id` | Remove only the selected Agentic trace from the local trace database; upstream GDELT, operational, supplier-document, chunk, and vector records remain intact. `DELETE /api/agentic/runs/<run-id>` |
| `POST /api/agentic/runs/{run_id}/approval` | Bearer, ADMIN or DOMAIN_EXPERT | Path `run_id`; JSON `decision` (`APPROVE` or `REJECT`) and non-empty `comment` | Record a human decision. `APPROVE` is accepted only when the returned `decision_case.status` is `READY_FOR_HUMAN_REVIEW`; `REJECT` remains available for an authorized reviewer. Neither action executes supplier or logistics work. `POST /api/agentic/runs/<run-id>/approval` with `{"decision":"REJECT","comment":"Supplier confirmation is still missing."}` |

## 5. JSON request examples

### Sync one current GDELT export

The live adapter is intentionally operator-triggered and bounded to one public
GDELT 2.0 events export. It writes the export metadata and checksum to the
local ingestion-run table, then the existing pipeline actions process the
stored snapshot.

```powershell
curl.exe -X POST "http://127.0.0.1:8001/api/gdelt/live/ingest" `
  -H "Authorization: Bearer <access_token>"
```

Then inspect `GET /api/gdelt/pipeline/summary` and continue with classify,
relevance, content, context, and incident extraction. A `502` means the public
manifest/export could not be validated or processed; the failure is persisted
in `GET /api/gdelt/live/status`.

### Create an administrator through the API

The user-management API is available only after a current ADMIN can log in.
Passwords are sent only in the HTTPS/local request body and are stored as
Argon2id hashes by the server. Never include a password in a URL or log.

```json
{
  "email": "new-admin@example.com",
  "password": "<private password of at least 12 characters>",
  "role": "ADMIN"
}
```

Use this request with `POST /api/auth/users` and an ADMIN bearer token.

### Evaluate a recovery scenario

```json
{
  "material_name": "Industrial Steel",
  "requested_quantity": 150,
  "unit": "kg",
  "destination_region": "India",
  "required_by_days": 6
}
```

`scenario_id` and `created_at` may be omitted; the server generates them.
Quantity must be positive and `required_by_days` may be zero (immediate need).
The evaluator only uses validated evidence from indexed documents. Missing or
ambiguous evidence remains visible in the outcome.

### Start an Agentic review run

```json
{
  "goal": "Prepare an evidence-backed recovery proposal.",
  "scenario": {
    "material_name": "Industrial Steel",
    "requested_quantity": 150,
    "unit": "kg",
    "destination_region": "India",
    "required_by_days": 6
  },
  "decision_context": {
    "incident_id": "<persisted-incident-id>",
    "assessment_id": "<persisted-assessment-id>",
    "correlation_id": "<persisted-correlation-id>",
    "entity_type": "SUPPLIER",
    "entity_id": "<persisted-entity-id>",
    "entity_name": "<matched-supplier-or-asset-name>",
    "correlation_match_type": "COMMODITY_COUNTRY",
    "correlation_strength": "MODERATE",
    "correlation_explanation": "The incident commodity matches an operational product linked to a supplier in the incident country.",
    "correlation_evidence_count": 3,
    "assessment_status": "EVIDENCE_COLLECTED",
    "exposure_level": "UNASSESSED",
    "risk_severity": "UNASSESSED"
  }
}
```

The response contains a generated `run_id`. Use it with `GET
/api/agentic/runs/{run_id}` to inspect the saved trace and later with the
approval route. The response also includes `decision_case`, with the linked
source systems, incident snapshot, operational assessment snapshot, supplier
document counts, and review reasons/actions. A run can only be decided while
its status is `WAITING_FOR_APPROVAL`; approval additionally requires the
combined case to be `READY_FOR_HUMAN_REVIEW`. `decision_context` is optional
for compatibility, but a production approval flow should provide only
IDs/status values already returned by the incident-risk workflow. It does not
fill in recovery quantity, dates, feasibility, or route values. In particular,
`UNASSESSED` is preserved when no approved exposure/severity policy exists.

### Run an incident-to-operations correlation pass

```json
{
  "page_size": 100,
  "max_incidents": 50,
  "as_of": "2026-11-28T12:00:00Z",
  "max_inventory_age_days": 30
}
```

All fields are optional. Omitting the body is also valid and uses the defaults.

### Search indexed source evidence

```json
{
  "query": "expedited lead time for industrial steel",
  "top_k": 5
}
```

Add `document_id` to constrain the search to one indexed document. The response
contains chunk ID, document ID, filename, optional page number, source text,
distance and similarity; preserve the source identifiers when displaying or
using retrieved evidence.

### Ask Research Copilot using the workspace configuration

```json
{
  "message": "Compare the supplier policy evidence with current public signals for industrial steel.",
  "history": [],
  "use_uploaded_data": true,
  "use_public_research": true,
  "provider": "workspace",
  "model": null,
  "api_key": null
}
```

The answer should include citations such as `[I1]` for an indexed supplier
document and `[P1]` for public GDELT metadata. If either source cannot be
retrieved, the response includes a `research_status` value such as
`no_indexed_matches`, `no_results`, or `unavailable`; it must not imply that
the missing source was searched successfully.

## 6. Data and side-effect boundaries

| API area | Primary store/source | What a write/action does | What it does not do |
| --- | --- | --- | --- |
| Authentication | `data/application/authentication.db` | Creates/updates users, audit entries, and last-login timestamp; signs short-lived JWTs. | Does not create a cloud identity or recover a forgotten password. |
| Documents/RAG | `data/rag/database/documents.db`, document files, ChromaDB | Extracts, chunks, indexes, reconciles, and retrieves supplier content. | A chunk is not an index; a pending/failed document is not searchable evidence. |
| GDELT | Official GDELT 2.0 manifest/export plus `data/external/gdelt/gdelt_intelligence.db` | Optionally syncs one checksum-verified live export, then imports/classifies/assesses/fetches/analyzes/extracts in explicit stages and records provenance. | It is not a background crawler; live ingestion does not execute article URLs, and article content may still fail source-by-source. |
| Operational model | Configured `operational-sample.json` (default local path in settings) | Reads/reloads local sample data and computes descriptive validation/summaries. | Does not write ERP records, receive live supplier updates, place orders, or route shipments. |
| Incident risk | GDELT incidents plus operational model and GDELT SQLite persistence | Saves incident/entity correlation assessment records. | Does not yet provide a validated probabilistic risk/exposure model. |
| Recovery | Indexed supplier evidence and deterministic recovery policy | Compares scenario constraints with explicit supplier evidence. | Similarity does not decide feasibility; missing facts are not inferred. |
| Agentic | Dedicated local AgentRun SQLite repository | Persists the workflow trace and human decision. | Does not execute external supplier, purchasing, stock, dispatch, or routing actions. |
| Research Copilot | Indexed document repository, GDELT DOC metadata, selected model provider | Produces a cited explanation/research response with source status. | Does not decide risk/recovery, write business records, or execute external actions. |

## 7. Route-to-UI mapping

| Frontend area | Main API routes |
| --- | --- |
| Login / identity | `/api/auth/login`, `/api/auth/me` |
| Executive Dashboard | `/api/dashboard/summary` |
| Global Intelligence | `/api/gdelt/live/*`, `/api/gdelt/*`, especially pipeline, events, article/context/incident list and detail routes |
| Content Quality | `/api/gdelt/articles/quality`, `/api/gdelt/articles/{article_id}/quality` |
| Risk Management | `/api/incident-risks/*` and the separate legacy `/api/risks*` routes |
| Knowledge & Documents | `/api/documents/*` |
| Supplier Intelligence | `/api/documents`, `/api/documents/index/status`, and supplier-evidence responses produced by recovery evaluation |
| Recovery Planning | `/api/recovery/strategies`, `/api/recovery/evaluate`, plus `/api/operations/*` context |
| Operational Supply Chain | `/api/operations/*` |
| Agentic Control Centre | `/api/agentic/runs*`, backed by `/api/recovery/evaluate` |
| Research Copilot | `/api/research/chat`, with `/api/ai/provider-config*` for saved provider settings |

The route-to-UI table describes current API relationships. Global Intelligence
now has visible controls for the live sync and each processing action; extraction
run history and some read-only diagnostics remain API/Swagger-first surfaces.

## 8. Angular integration notes

- Base URL is centralized in `frontend/src/app/core/config/api-config.ts`.
- The auth service posts URL-encoded login form data and stores the returned
  token in session storage; the bearer interceptor adds it to protected API
  requests.
- The API enables CORS for `http://localhost:4200` and
  `http://127.0.0.1:4200` in local development.
- If the backend port changes, update the single frontend API base setting.
- A browser `401` normally means missing/expired/invalid credentials. A `403`
  means the role is authenticated but not permitted. A `503` from login means
  the API token-signing setup needs attention; it is not a password error.

## 9. Troubleshooting the reported login failure

The supplied browser screenshot shows the expected `POST
/api/auth/login` URL-encoded request reaching the API on port `8001` and getting
`500`. The local admin-creation output shows a user was created in the
configured auth database. The most likely cause is that the Uvicorn process was
started in another shell or before the signing key was set. The creation
script's environment does not flow backward into a separate, already-running
API process.

The backend now has a persistent root `.env` key and a launcher that supplies
it to Uvicorn. It also catches a missing/invalid signing configuration and
returns `503` with a safe instruction instead of an unhandled `500`. Stop the
old process and restart it using Section 1. Then:

1. Open `http://127.0.0.1:8001/api/health` and expect `200`.
2. Retry login with the created ADMIN account using URL-encoded `username`
   and `password` fields.
3. On success, use the token with `GET /api/auth/me`; expect the account's
   current role to be `ADMIN`.
4. If login still fails, read the Uvicorn terminal immediately after the
   request. `401` indicates credential/account validation; `503` indicates
   signing setup; a remaining `500` points to a different API-side failure and
   the corresponding traceback is needed to identify it.

The password was visible in the submitted DevTools screenshot, and the
terminal screenshot also displayed the JWT signing value. Change the password
and rotate the signing value; do not reuse credentials that have appeared in a
screenshot. Rotating the signing value invalidates existing login tokens.

## 10. Source files and change ownership

- Route registration and global authentication boundary:
  `backend/app/main.py`
- Request validation and route-specific status mapping:
  `backend/app/api/routes/`
- Pydantic request/response contracts:
  `backend/app/schemas/`
- Bearer-token validation and role dependencies:
  `backend/app/core/dependencies.py`
- JWT/password primitives:
  `backend/app/core/security.py`
- Account authentication and token issuance:
  `backend/app/services/auth/authentication_service.py`
- Frontend base URL and auth client:
  `frontend/src/app/core/config/api-config.ts` and
  `frontend/src/app/core/services/auth.ts`

For exact generated request and response schemas, open Swagger UI and expand
the operation. When changing a route, update the route table, workflow notes,
the relevant milestone record, and `docs/rag-milestones/REQUIREMENTS-REGISTER.md`.
