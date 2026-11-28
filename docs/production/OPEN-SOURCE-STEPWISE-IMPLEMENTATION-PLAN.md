# SupplyShieldAI — Open-Source Stepwise Implementation Plan

Last reviewed: 2026-11-27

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
| 3 | Live/free data adapters and freshness pipeline | PLANNED | Source adapters ingest approved open data into raw/normalized tables with provenance, freshness, and failure state |
| 4 | Business decision layer | PLANNED | The application produces explainable exposure, impact, mitigation, routing, and five/ten-day recovery outputs from operational and external signals |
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

From the repository root, the local API launcher creates/persists a private
JWT signing key if needed and provides it to Uvicorn:

```powershell
python backend/scripts/create_local_user.py --email admin@example.com --role ADMIN
```

The script asks for the password twice and stores only an Argon2id hash in the
local SQLite authentication database.

### Manual browser verification

1. Start the backend from the repository root with
   `D:\SupplyShieldAI\run_local_api.ps1` and open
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
2. Step 3: add open/free source adapters one at a time, beginning with the
   source whose licensing, rate limits, and reliability are documented.
3. Step 4: turn those facts into explainable business decisions, route options,
   and time-to-recovery scenarios.
4. Step 5: only then evaluate local multi-step AI assistance. LangChain and
   LangGraph remain paused until there is a verified need for orchestration.

## Product-flow review — 2026-11-28

The page sequence previously shown in the frontend roadmap overstated the
current integration. There are two separate tracks:

1. Stored GDELT events/articles → GDELT classification, article relevance,
   article fetch/context analysis, incident extraction → incident-to-operations
   correlation in Risk Management.
2. Supplier documents → chunk/index/retrieval → deterministic recovery
   evaluation → optional Agentic trace and human decision.

The first track's ingestion/classification/relevance/article-fetch/content/
context/extraction stages have backend APIs, but Global Intelligence currently
does not expose controls to run them. The
second track does not use Risk Management output. The Step 4 business-decision
layer is the planned point to connect validated external incidents, operational
impact, supplier evidence, and recovery options. No exposure score, mitigation,
route, or five/ten-day output should be described as implemented before that
work is built and verified.

The current UI correction binds the incident list/detail response and carries
Recovery Planning scenario fields into Agentic Control Centre. It clarifies
the existing boundary but does not complete the GDELT processing controls or
Step 4 cross-track decision layer. Step 2 remains awaiting the user's manual
operational-data acceptance.

## Change-log rule

When a step changes behavior, update this plan, the requirements register, the
step-specific record, and the project knowledge roadmap in the same work
session. Never mark a proposed integration as live without a timestamped
source, freshness value, and repeatable test evidence.
