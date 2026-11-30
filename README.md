# SupplyShield AI

SupplyShield AI is an evidence-backed supply-chain risk and recovery
decision-support platform. It helps a supply-chain analyst move from an
external disruption signal to an operational assessment, supplier-policy
evidence, recovery options, and a governed human decision.

**Demo purpose:** provide an explainable IIT Roorkee demonstration of how
external intelligence, operational records, document RAG, deterministic
recovery rules, and human-controlled Agentic workflows fit together. The demo
must show what is known, what is missing, where each value came from, and what
still requires human confirmation.

**Last reviewed:** 29 November 2026
**Repository:** `Nitrick/SupplyShieldAI`
**Current application:** Angular 21 frontend + FastAPI backend
**Current demo data:** local operational sample data plus a persisted GDELT
2.0 snapshot. A bounded, operator-triggered live GDELT sync is now available;
the operational model remains explicitly labelled local/sample until a live
operations source is approved.

## Product boundary

SupplyShield AI is a decision-support system, not an autonomous supply-chain
operator.

- Deterministic services calculate operational and recovery outcomes.
- RAG retrieves traceable evidence from indexed supplier documents.
- GDELT processing supplies external event/article signals and extracted
  incidents for investigation.
- Agentic Control Centre prepares an evidence-backed proposal and pauses for
  a role-authorized human decision.
- The system does not place orders, dispatch shipments, contact suppliers,
  change inventory, or execute external logistics actions.
- An LLM must not replace deterministic feasibility or policy rules.
- Missing inventory, capacity, dates, routes, guarantees, or supplier
  confirmations remain missing; the application must not infer them.

## Connected workflow

The implemented vertical slice is:

```text
GDELT event/article
  → event classification and article relevance
  → article fetch, content quality, and context analysis
  → extracted incident and source evidence
  → Risk Management incident-to-operations assessment
  → Recovery Planning receives persisted risk context while the user enters
    explicit recovery scenario values
  → supplier-document RAG and deterministic recovery evaluation
  → Agentic combined decision case: persisted GDELT incident + operational
    assessment + supplier-policy evidence
  → human approval or rejection record (approval is blocked if the case is
    unlinked, inconsistent, or missing required evidence)
```

The connection is intentionally controlled. Risk Management currently stores
correlation/evidence and leaves exposure and severity as `UNASSESSED` until an
approved scoring policy exists. Agentic resolves the persisted incident and
assessment by ID and displays them alongside the RAG evidence; it does not
re-fetch GDELT or invent a score. Recovery Planning does not infer quantities,
dates, routes, or feasibility from an incident. Approved business
impact/routing policy, live operational adapters, and a post-approval action
plan remain the next product-closure areas.

## What the screens mean

| Area | User purpose | Main evidence or action |
| --- | --- | --- |
| Executive Dashboard | See the current control-tower summary | Operational positions, saved risk assessments, relevant articles, and extracted incidents |
| Global Intelligence | Process and investigate external signals | GDELT stages, source articles, relevance, context, incidents, and evidence |
| Content Quality | Inspect persisted article-quality assessments | Quality status, rule version, flags, and article inspection drawer |
| Risk Management | Correlate incidents with operational records | Matched entities, assessment status, operational evidence, and review context |
| Knowledge & Documents | Register supplier evidence for RAG | Upload, validate, chunk, index, inspect, and retrieve documents |
| Supplier Intelligence | Check document/evidence readiness | Registered sources, indexed sources, failures, and readiness status |
| Operational Supply Chain | Inspect the normalized operational model | Suppliers, inventory, orders, shipments, routes, transport, freshness, and validation |
| Recovery Planning | Compare supplier recovery options | Standard/expedited deterministic outcomes and source references |
| Agentic Control Centre | Prepare and govern a proposal | Evidence trace, recommendations, context, and human approval/rejection |

Dashboard cards are data summaries, not independent risk decisions:

- **Inventory positions** come from the operational supply-chain model.
- **Assessed risks** come from persisted incident-risk assessments.
- **Potentially relevant articles** come from GDELT relevance assessment.
- **Extracted incidents** come from the persisted incident register.

## Architecture

```text
Angular frontend
        │ authenticated HTTP/JSON
        ▼
FastAPI API (/api)
   ┌────┼───────────────┬───────────────┐
   ▼    ▼               ▼               ▼
SQLite  ChromaDB       local files      GDELT SQLite
auth    vectors        documents        events/articles/incidents
                         │
                         ▼
                    Ollama (optional/local)
                    embeddings and local AI support
```

The backend remains the business-logic and security boundary. The Angular
application is the current complete UI. Streamlit is the intended future IIT
Roorkee hosting/demo direction, but Streamlit cannot host the existing Angular
application and FastAPI API as an unchanged multi-service stack. See the
[deployment assessment](docs/production/DEMO-DEPLOYMENT-OPTIONS.md) before
choosing a hosted shape.

## Repository map

```text
backend/                         FastAPI application, services, schemas, repositories
frontend/                        Angular application and shared dark UI shell
data/interim/                    Local operational sample and intermediate data
data/reference/                  Recovery policy and reference configuration
data/external/gdelt/             GDELT database and extracted input data
data/rag/                        Local document/vector persistence area
pipelines/                       Validation and deterministic data-processing scripts
deployment/                      Deployment notes and packaging material
docs/production/                 Setup, API, identity, operational, and deployment records
docs/rag-milestones/             RAG requirements and milestone evidence
docs/features/                   Feature-level specifications
run_local_api.ps1                Local API launcher with JWT configuration
```

## Local setup

### Prerequisites

- Windows PowerShell for the maintained local launcher.
- Python and the project virtual environment at `.venv`.
- Node.js/npm for the Angular frontend.
- Ollama only when performing embedding-dependent document indexing; the API
  can still be used for read-only or deterministic paths that do not require
  embeddings.

### Start the API

The launcher uses the ignored project-root `.env`, creates a valid local JWT
signing key and a persistent Fernet provider-encryption key if needed, then
starts the API on port `8001`. Use the launcher so authentication and the
Research Copilot settings use the same process configuration.

```powershell
Set-Location D:\SupplyShieldAI
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\run_local_api.ps1
```

In a second terminal:

```powershell
cd frontend
npm install
npm start
```

Open `http://127.0.0.1:4200`.

### Create a local test user

The command prompts for the password and does not put it in shell history.
Use a private account for each developer or demo environment.

```powershell
Set-Location D:\SupplyShieldAI
& ".\.venv\Scripts\python.exe" backend/scripts/create_local_user.py `
  --email demo-admin@example.com `
  --role ADMIN
```

Available roles:

| Role | Intended use |
| --- | --- |
| `ADMIN` | Business workflows, user administration, audit access, and Agentic decisions |
| `ANALYST` | Read/run business workflows and inspect evidence; no user administration or Agentic decision |
| `DOMAIN_EXPERT` | Business workflows and human Agentic decisions; no user administration unless also `ADMIN` |

Never commit `.env`, passwords, JWT keys, access tokens, or a real user
database. For a hosted demo, provision a new secret and new demo account.

## Research Copilot and model configuration

Research Copilot is an optional, evidence-grounded assistant at
`/research-copilot`. It is not the authority for risk severity, recovery
feasibility, routing, or approvals. Those remain deterministic backend
workflows and role-authorized human decisions.

The request flow is:

```text
Angular chat
  → authenticated /api/research/chat
  → saved provider configuration (or one-request key)
  → indexed-document retrieval and/or GDELT public metadata
  → selected model
  → answer with [I#] internal and [P#] public source references
```

The configuration is provider-neutral. The built-in choices cover common
providers, while **Custom provider** accepts a provider name, model, endpoint,
and protocol. This supports Gemini, Ollama, hosted OpenAI-compatible APIs, and
other platforms without another frontend release.

Supported provider examples are:

| Provider | Credential source | Model behavior | Current boundary |
| --- | --- | --- | --- |
| Workspace | Backend `OPENROUTER_API_KEY` | `OPENROUTER_MODEL`, default `openai/gpt-4o-mini` | Shared workspace configuration; never sent to Angular |
| OpenRouter | Saved encrypted user key | User-supplied model, otherwise the workspace default | External provider; usage limits/charges apply |
| OpenAI | Saved encrypted user key | Defaults to `gpt-4o-mini` unless overridden | External provider; usage limits/charges apply |
| Anthropic | Saved encrypted user key | Model is required | External provider; usage limits/charges apply |
| Google Gemini | Saved encrypted user key | User-supplied Gemini model | Gemini Generate Content API |
| Ollama / local model | Optional local credential | User-supplied local model | OpenAI-compatible endpoint; normally no key |
| Custom provider | Optional or required key, depending on the endpoint | User-supplied model | OpenAI-compatible, Anthropic Messages, or Gemini protocol |

Use **Settings → API Configuration** to save a provider. Saved personal
credentials are encrypted in the backend authentication database and are never
returned to the browser; the encryption key is
`PLATFORM_CONFIG_ENCRYPTION_KEY` and must remain stable for the deployment.
The chat page never writes a personal key to browser storage. Provider
credentials are entered and tested only through API Configuration.

The saved row is keyed by the authenticated user's `user_id`. Returning to the
API Configuration page reloads that user's provider, model, endpoint, protocol,
and masked-key state. The workspace default remains server-side OpenRouter
(`OPENROUTER_API_KEY` and `OPENROUTER_MODEL`); do not paste that secret into
Angular, README files, commits, screenshots, or chat messages. See the
[provider configuration guide](docs/production/API-PROVIDER-CONFIGURATION-GUIDE.md)
for the request contract and manual test steps.

Uploaded-document evidence is limited to documents that are `INDEXED` and
retrievable. Public research uses the GDELT DOC API for article metadata; it
does not claim to have fetched or read the full article. If no evidence is
available, the assistant must say so. Research Copilot currently calls the
selected external provider; it does not silently fall back to Ollama or make
autonomous business/logistics changes. See the dedicated
[Research Copilot feature record](docs/features/RESEARCH-COPILOT.md) and the
[API guide](docs/production/API-REFERENCE-AND-WORKFLOW-GUIDE.md) for request
examples and failure behavior.

## Demonstration sequence

Use this order when presenting or manually testing the application:

1. Sign in and open the Executive Dashboard to establish the current data
   summary.
2. In Global Intelligence, refresh the pipeline summary. If the local GDELT
   database has no events, run the stages in order: **Ingest → Classify →
   Assess relevance → Fetch content → Analyze context → Extract incidents**.
3. Inspect an extracted incident. Review its source article, evidence, and
   the link into Risk Management.
4. In Risk Management, run the incident-to-operations assessment and inspect
   the matched supplier/product/location evidence. `UNASSESSED` exposure and
   severity are expected until the scoring policy is approved.
5. Follow the assessment into Recovery Planning. Enter recovery quantity,
   destination, and required-by days explicitly; do not expect the incident
   to invent those values.
6. Upload and index supplier-policy documents in Knowledge & Documents, then
   evaluate the recovery scenario. Inspect source document, chunk, field,
   value, constraint, and missing-confirmation details.
7. Open the proposal in Agentic Control Centre. Confirm the combined decision
   case shows the GDELT incident evidence, operational assessment, indexed
   supplier-document coverage, recommendations, and `WAITING_FOR_APPROVAL`.
   If the local database has no extracted incidents or assessments, the case
   must say `UNLINKED`; that is an honest data state, not a successful
   combined demo.
8. Approve or reject only with a reason. Approval is accepted only for a
   `READY_FOR_HUMAN_REVIEW` combined case; rejection remains available for an
   authorized reviewer. The action records the human decision and does not
   execute an order, shipment, or supplier action.

For GDELT article fetching, external websites may be unavailable or return
unusable content. The correct result is a persisted failure/quality state,
not an artificial success. Use small fetch/analyze limits during a demo.

## API workflow

The backend exposes the documented application routes registered in
`backend/app/main.py`. The complete route table, request parameters, examples,
auth roles, persistence behavior, and cross-module boundaries are maintained in the
[API Reference and Workflow Guide](docs/production/API-REFERENCE-AND-WORKFLOW-GUIDE.md).
Use `/docs` as the executable OpenAPI contract.

The most important route groups are:

- `/api/auth/*` — login, current user, user administration, audit.
- `/api/gdelt/*` — event/article/relevance/context/incident processing.
- `/api/incident-risks/*` — incident-to-operations correlation and assessments.
- `/api/operations/*` — suppliers, inventory, purchase orders, shipments, and
  data freshness/validation.
- `/api/documents/*` and `/api/recovery/*` — document lifecycle, retrieval,
  deterministic recovery evaluation, and evidence.
- `/api/agentic/*` — trace creation, run inspection, and role-authorized human
  approval/rejection.
- `/api/research/chat` — evidence-grounded Research Copilot using indexed
  documents and optional GDELT public metadata.
- `/api/ai/provider-config*` — authenticated provider/model configuration,
  encrypted credential storage, and connection testing.
- `/api/health/*` — liveness and readiness checks.

The GDELT processing order is explicit and each stage is separately exposed:

```text
GET pipeline summary
POST ingest
POST classify
POST assess relevance
POST fetch article content
POST analyze article context
POST extract incidents
GET incident detail
POST incident-risk assessment
```

For a large local export, `POST /api/gdelt/ingest` writes in batches and is
safe to repeat by event ID. Do not start a second ingestion while one is in
progress; the API returns `409 Conflict` so the frontend can keep the operator
in a single auditable run.

The frontend must show the purpose and source identifiers for every user-facing
workflow API. If an endpoint is internal orchestration, document that boundary
instead of leaving it unexplained.

## Data and trust rules

- `data/interim/operational-sample.json` is local synthetic/demo data and is
  intentionally labelled `LOCAL_SAMPLE` and `STALE` where appropriate.
- The checked-in GDELT database is a stored local snapshot. A bounded,
  operator-triggered live sync can refresh a local snapshot, but it is not a
  background live feed.
- `data/external/gdelt/gdelt_intelligence.db` is managed with Git LFS; do not
  treat a local database mutation as a source-code change.
- Only indexed supplier documents count as current RAG evidence.
- Similarity/retrieval is not feasibility. Deterministic recovery constraints
  decide outcomes.
- Supplier-dependent conditions require explicit confirmation and human review.
- External live-source adapters, approved scoring/routing policy, and a
  five/ten-day business decision layer remain planned work.

## Verification

Run backend tests from the repository root with both import locations present:

```powershell
Set-Location D:\SupplyShieldAI
$env:PYTHONPATH = "D:\SupplyShieldAI;D:\SupplyShieldAI\backend"
& ".\.venv\Scripts\python.exe" -m pytest backend/tests -q
```

Run frontend tests and a production build:

```powershell
Set-Location D:\SupplyShieldAI\frontend
npm test -- --watch=false
npm run build
```

The latest recorded verification is tracked in the project handover and
requirements register. The co-pilot-specific unit tests must pass alongside
the full backend suite, the 4 frontend tests, and the Angular production
build. Dependency warnings and style-budget warnings should be recorded, not
silently ignored.

## Documentation and maintenance contract

Read these before changing a workflow:

- [Project handover](docs/PROJECT_HANDOVER_FOR_TEAMMATE.md) — complete
  continuity and prior decisions.
- [Project roadmap](docs/PROJECT_KNOWLEDGE_AND_ROADMAP.md) — architecture,
  ownership, change history, and product acceptance gate.
- [Requirements register](docs/rag-milestones/REQUIREMENTS-REGISTER.md) —
  requirement status and verification evidence.
- [API reference](docs/production/API-REFERENCE-AND-WORKFLOW-GUIDE.md) — route
  contracts and examples.
- [RAG milestone records](docs/rag-milestones/) — RAG 9.2.8 through 10.0.
- [Frontend records](docs/frontend/) and [Agentic records](docs/agentic/) — UI
  and workflow implementation history.
- [Deployment assessment](docs/production/DEMO-DEPLOYMENT-OPTIONS.md) —
  Streamlit, Angular/FastAPI, persistence, and hosting alternatives.

For every meaningful change:

1. Identify the affected user flow, API, data model, and source of truth.
2. Update the relevant Markdown record and requirements status in the same
   work session.
3. Preserve source identifiers, freshness, missing-data states, and role
   boundaries in the UI.
4. Add or update automated tests, then perform the manual route test.
5. Record what is implemented, what is verified, what is assumed, and what
   remains open.
6. Review Parv's PR changes and mandatory `parv_changes.md` before merging;
   never deploy or merge an unreviewed change.

## Deployment status

No deployment has been performed from this repository. Streamlit is the
intended no-budget IIT Roorkee demo direction, but a complete hosted demo must
provide a reachable FastAPI service, persistent authentication/document/vector
storage, a supported embedding/model runtime, secure secrets, and exact CORS
configuration. If those are unavailable, use the local Angular + FastAPI demo
or a seeded read-only showcase and label its limitations honestly.

Deployment requires explicit approval after the target host, data persistence,
secrets, and smoke-test plan are confirmed.

## Development status

The application is actively being completed in vertical slices. The current
priority is production closure of the connected deterministic workflow before
adding LangChain/LangGraph or broader multi-agent behavior. AI assistance may
explain and summarize, but business-rule authority remains deterministic and
human-controlled.
