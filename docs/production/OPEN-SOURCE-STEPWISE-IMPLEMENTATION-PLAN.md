# SupplyShieldAI — Open-Source Stepwise Implementation Plan

Last reviewed: 2026-11-29

## Purpose

This is the execution plan for closing the unfinished product areas in small,
testable slices. Every step must leave four records:

1. implementation changes,
2. automated verification,
3. a manual verification script with expected results, and
4. a dated change log explaining why the change matters to an end user.

The project remains local-first and open-source during this phase. No paid API,
hosted model, LangChain, LangGraph, or deployment action is required for the
steps below. Deployment and merge remain approval-gated.

## Delivery order

| Step | Focus | Current state | Completion gate |
| --- | --- | --- | --- |
| 1A | Identity foundation: local login, session, route guard, logout, role-aware UI | VERIFIED | User manual validation reported complete; automated frontend/auth checks pass |
| 1B | API authorization and administrator lifecycle | VERIFIED — user manual test reported complete | Business API routes return 401/403 correctly; admin can manage local users; audit record exists |
| 2 | Production closure and operational supply-chain model | IMPLEMENTED — manual check next | Canonical suppliers, products, locations, inventory, orders, shipments, and freshness metadata are validated and visible |
| 3 | Live/free data adapters and freshness pipeline | IN VERIFICATION — GDELT adapter implemented | One bounded GDELT 2.0 export can be synchronized, checksum-verified, normalized, persisted with provenance, and processed through the visible pipeline; additional open sources and manual acceptance remain |
| 4 | Business decision layer | IN PROGRESS — correlation bridge | Incident impact validation and incident-to-asset evidence are connected to Recovery/Agentic context; approved exposure/severity/routing rules and complete time-to-recovery outputs remain |
| 5 | Advanced local AI assistance | DEFERRED | Only starts after Steps 1–4 are verified; deterministic services remain the authority |
| 6 | Deployment and observability hardening | APPROVAL-GATED | Environment, secret, storage, CORS, backup, monitoring, and deployment target are explicitly approved |

## Step 1A — Identity foundation

### Why this is first

Authentication and role context are prerequisites for safely exposing business
decisions. The current backend already had a useful identity core, but the
frontend did not use it. Step 1A closes that user-facing gap without pretending
that API authorization or an administrator console is complete.

### Implemented slice

- Angular `/login` route with dark enterprise styling.
- OAuth2-compatible form submission to `POST /api/auth/login`.
- Session-only browser storage for the access token and public user record.
- Bearer-token HTTP interceptor for API requests.
- `401` handling that clears the session and returns the user to `/login`.
- Guarded application shell routes.
- Header role/email context and click-to-sign-out behavior.
- Agentic approval controls visible only to `ADMIN` and `DOMAIN_EXPERT` users.
- Local interactive user-provisioning script; passwords are entered without
  putting them in shell history.

### Existing backend contract used by the slice

- `POST /api/auth/login`
- `GET /api/auth/me`
- roles: `ADMIN`, `ANALYST`, `DOMAIN_EXPERT`
- Argon2id password hashes
- short-lived JWT access tokens
- SQLite user database under `data/application/authentication.db`

### Explicit boundary

Step 1A protects the Angular application experience and establishes role-aware
behavior. Direct business API authorization is Step 1B. Until Step 1B is
verified, the application must not be presented as production-secure merely
because the login screen exists.

## How to test Step 1A

### Automated checks

From the repository root:

```powershell
Set-Location -LiteralPath D:\SupplyShieldAI\frontend
npm test -- --watch=false
npm run build
```

Expected result:

- frontend test command exits with code `0`;
- all frontend tests pass;
- production build exits with code `0`;
- any existing component-style budget warning is recorded but does not hide a
  compiler error.

### Prepare a local manual account

From the repository root, after setting `AUTH_JWT_SECRET` to a local secret of
at least 32 characters:

```powershell
python backend/scripts/create_local_user.py --email admin@example.com --role ADMIN
```

The script asks for the password twice and stores only an Argon2id hash in the
local SQLite authentication database.

### Manual browser verification

1. Start the backend from `D:\SupplyShieldAI\backend` and open
   `http://127.0.0.1:8001/docs`.
2. Start the Angular frontend from `D:\SupplyShieldAI\frontend` and open
   `http://127.0.0.1:4200/dashboard`.
3. Confirm an unauthenticated browser is redirected to `/login`.
4. Enter the local account and sign in.
5. Confirm the dashboard loads, the header shows the role/email context, and
   the browser Network requests contain a bearer token after login.
6. Open Agentic Control Centre. With an `ADMIN` or `DOMAIN_EXPERT` account,
   confirm the human approval controls are visible. With an `ANALYST` account,
   confirm the trace remains inspectable but approval controls are replaced by
   the review-access explanation.
7. Click the user context in the header and confirm the session is cleared and
   `/login` is shown.
8. Attempt `/dashboard` again and confirm the guard redirects to `/login`.
9. Enter an incorrect password and confirm a visible error message appears;
   no password is written to the session storage.

### Expected outcomes and why they matter

| Check | Expected output | Why it matters |
| --- | --- | --- |
| No session | `/login` | Unauthenticated users do not enter the workspace UI |
| Valid login | Dashboard loads; role/email visible | The user can understand their operating context |
| Invalid login | Clear error; no session | Failed identity proof does not create access |
| Role-aware Agentic page | Admin/domain expert can decide; analyst can inspect only | Human approval is not presented to every role |
| Logout | Session cleared; protected route returns to login | Shared workstations do not retain access |
| Expired/invalid API token | Interceptor clears session and returns to login | Stale sessions fail closed at the UI boundary |

## Next implementation queue

Do not begin the next product capability until the current step's automated and
manual checks are recorded as passed.

1. Complete the Step 2 manual operational-data checklist in
   `docs/production/STEP-2-OPERATIONAL-SUPPLY-CHAIN-MODEL.md`.
2. Manually run and accept the GDELT live adapter. Then add open/free source
   adapters one at a time, with licensing, rate limits, freshness, and failure
   behavior recorded before each source is called live.
3. Complete Step 4: turn validated incidents, operational entities, supplier
   evidence, and explicit recovery inputs into explainable impact, mitigation,
   routing, and time-to-recovery scenarios.
4. Step 5: only then evaluate local multi-step AI assistance. LangChain and
   LangGraph remain paused until there is a verified need for orchestration.

## Product-flow review — 2026-11-29

The page sequence previously shown in the frontend roadmap overstated the
current integration. There are two separate tracks:

1. Live or stored GDELT events/articles → local auditable snapshot → GDELT
   classification, article relevance, article fetch/content quality/context
   analysis, impact validation, incident extraction → incident-to-operations
   correlation in Risk Management.
2. Supplier documents → chunk/index/retrieval → deterministic recovery
   evaluation → optional Agentic trace and human decision.

The first track's live sync, ingestion, classification, relevance, article
fetch/content-quality, context, impact validation, and extraction stages now
have visible controls and persisted status. The second track remains the
supplier-document RAG/recovery path. Risk Management output is now carried as
explicit context into Recovery Planning and Agentic review, but the Step 4
business-decision layer is not complete: no approved exposure score,
mitigation, route selection, or five/ten-day output should be described as
implemented until those rules and tests exist.

The current UI binds incident detail, content-impact validation, persisted
incident-to-asset match evidence, and Recovery/Agentic context. Step 2 and the
populated live-flow manual acceptance remain open. Post-approval actions remain
intentionally out of scope; the human gate still records a decision without
executing an order, shipment, or supplier action.

## Implementation record — 2026-11-29

- Added `GET /api/gdelt/live/status` and `POST /api/gdelt/live/ingest`.
- The live adapter reads the official GDELT 2.0 manifest, verifies the archive
  MD5, enforces bounded archive/member sizes, accepts the 61-column export,
  stores the export URL/timestamp/checksums/result in SQLite, and records safe
  failure states.
- Global Intelligence now labels live versus local data and exposes the live
  sync before the existing classify → relevance → fetch → context → extract
  sequence.
- Incident detail now shows the persisted content-quality/impact decision and
  its evidence, outcome, reason codes, confidence, and limitations.
- Risk Management, Recovery Planning, and Agentic Control Centre now carry the
  persisted asset-match explanation and identifiers forward.
- Verification: 505 backend tests, 4 frontend tests, and production build
  passed; existing SCSS budget warnings remain. Actual network live sync and
  populated UI acceptance still require the user's manual run.

## Research Copilot implementation boundary — 2026-11-29

The merged co-pilot is an optional explanation/research layer, not the next
deterministic decision layer. It can use indexed supplier-policy chunks and
bounded GDELT public metadata, cite `[I#]`/`[P#]` sources, and suggest a
focused follow-up. It cannot set risk severity, approve recovery, choose a
route, or execute a supply-chain action.

The supported provider paths are workspace OpenRouter, personal OpenRouter,
OpenAI, and Anthropic. The workspace key/model remain backend environment
settings. Personal provider settings are saved per user with a persistent
Fernet encryption key; one-request keys are not persisted in the browser. This
is not yet a local-only or zero-cost model path. LangChain, LangGraph, and
multi-agent orchestration remain deferred until the core deterministic
workflow and manual acceptance are complete.

See `docs/features/RESEARCH-COPILOT.md` for the full route contract and
manual checks. A provider/network failure must produce a visible error and
must never be rendered as a grounded answer.

## Change-log rule

When a step changes behavior, update this plan, the requirements register, the
step-specific record, and the project knowledge roadmap in the same work
session. Never mark a proposed integration as live without a timestamped
source, freshness value, and repeatable test evidence.
