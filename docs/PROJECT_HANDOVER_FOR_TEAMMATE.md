# SupplyShield AI — Complete Project Handover and Continuity

**Prepared:** 29 November 2026
**Repository:** `Nitrick/SupplyShieldAI`  
**Current local branch:** `ResearchCopilot`
**Current recorded HEAD:** `9df7e9e9e77306cbc594a62bbd178c41b83a942c` (working tree has local changes)
**Purpose:** Give a teammate or another AI tool the complete project context without depending on the original chat history.

This is a living handover. Read it before changing code. Update it, the relevant
milestone record, and the requirements register in the same work session as any
meaningful implementation or deployment change.

## 1. Executive status

SupplyShield AI is a supply-chain risk and recovery decision-support platform.
The verified system currently contains:

- A FastAPI backend with authentication, dashboard, GDELT intelligence,
  incident-risk, RAG document, recovery, health/readiness, reconciliation, and
  initial Agentic APIs.
- A deterministic supplier-evidence extraction and recovery-evaluation path.
- An Angular control surface with dashboard, Global Intelligence, Content
  Quality, Risk Management, Knowledge & Documents, Supplier Intelligence,
  Recovery Planning, and Agentic Control Centre routes.
- A dark enterprise application shell with grouped navigation, responsive layout,
  collapsible sidebar, route-derived context, SVG icons, and shared component
  styling.
- An authenticated Operational Supply Chain workbench that exposes the local
  operational data model, validation state, freshness, inventory, suppliers,
  shipments, and operational risk summaries.
- RAG 9.2.8 through RAG 10.0 implementation records, requirements tracking,
  Agentic implementation records, frontend records, and data-quality reports.
- A bounded, operator-triggered live GDELT 2.0 export adapter with checksum,
  freshness, provenance, and failure-state records.
- Visible Global Intelligence processing controls for live/local snapshot →
  classification → relevance → content quality → context → impact validation
  → incident extraction.
- Explainable incident-to-asset correlation detail, carried into Recovery
  Planning and Agentic context without inventing severity or recovery values.

The current product has a connected, but deliberately bounded, business flow:
validated GDELT incident evidence can now be correlated to operational assets
and carried into Recovery Planning and Agentic review. The supplier-policy RAG
evaluator still requires an explicit recovery scenario, and the complete
business decision case, approved scoring/routing policy, live operations feed,
and post-approval action plan remain open; see the 29 November addendum in
section 19.

The verified product boundary is intentionally conservative:

- Deterministic services calculate outcomes and enforce business rules.
- RAG supplies traceable evidence from indexed documents.
- The first Agentic workflow prepares a proposal and stops for human approval.
- No supplier order, purchasing, logistics, dispatch, supplier communication,
  or other autonomous external action is implemented.
- No LLM is allowed to decide recovery feasibility.

The current product is Angular + FastAPI, while Streamlit is the user's
intended IIT Roorkee demo platform. The existing API URL is configurable; the
main adaptation is the Streamlit UI and the hosting/persistence boundary for
the API and its data. See
`docs/production/DEMO-DEPLOYMENT-OPTIONS.md` for the corrected integration
paths. The user does not want a separate local demo treated as the deliverable.

## 2. User decisions and continuity from the original conversation

These decisions are part of the project requirements and should not be lost:

1. The user wanted RAG 9.3 through RAG 10.0 completed before moving to broader
   Agentic AI and frontend work. That sequence was followed at the backend
   boundary: the RAG 9.8–10.0 operational/end-to-end slice was completed and
   verified before the initial Agentic workflow was added.
2. Every meaningful implementation must have Markdown records explaining what
   changed, why it changed, where it lives, how it works, what benefit it gives,
   how it was verified, and what remains. This is why the repository contains
   milestone records, the requirements register, the project roadmap, the
   frontend log, the Agentic log, and this handover.
3. The user wanted to test and run the existing code before starting advanced
   functionality. Do not add broader Agentic capabilities or deployment work
   before the current code and deployment target are agreed and tested.
4. The user reviewed the frontend visually and rejected inconsistent styling.
   The approved direction is a complete dark theme: shell, navigation, panels,
   partitions, datasets, tables, controls, modals, drawers, notices, and data
   lists must all use the same dark treatment with high-contrast text.
5. Global Intelligence and Agentic Control Centre were the closest visual
   references. Content Quality, Knowledge & Documents, Supplier Intelligence,
   Recovery Planning, and Risk Management were required to match them.
6. The user specifically rejected corrupted/mojibake icons and requested stable
   SVG or equivalent icons. The dashboard and Risk Management were corrected.
7. The user specifically called out the following visual defects:
   - Content Quality: white Quality Status dropdown, white Rule Version field,
     white table header/rows, white Inspect buttons, white summary/modal cards,
     and a white detail drawer header.
   - Knowledge & Documents: gray/white Refresh control, inconsistent file
     picker, upload/search controls, and source-register styling.
   - Supplier Intelligence: white/legacy Refresh control and inconsistent
     source-health actions.
   - Risk Management: legacy light execution controls and surfaces.
8. The user does not want a PR merged without review. Parv's PR must be checked,
   especially its mandatory `parv_changes.md`, before merge.
9. The user wants to be asked for explicit permission before any deployment.
   No deployment has been performed from this handover.
10. The earlier OLM/Codex subscription question was separate from the
    SupplyShield implementation. No OLM subscription or external AI service
    entitlement has been added as a project dependency.

## 3. Original baseline and non-negotiable engineering contract

This section preserves the original starting handover. It is historical context
for a teammate: the failure described below was the starting condition, not the
current status after the completed RAG work.

### Original repository and environment

- Repository: `Nitrick/SupplyShieldAI`.
- Local repository: `D:\SupplyShieldAI`.
- Backend: `D:\SupplyShieldAI\backend`.
- Original environment: Windows, PowerShell 5.1, Python 3.14.7, FastAPI,
  Pydantic, pytest 9.2.0, SQL/database-backed document storage, RAG supplier
  evidence extraction, and deterministic recovery evaluation.
- The original virtual environment was `D:\SupplyShieldAI\.venv` and could be
  activated with:

  ```powershell
  D:\SupplyShieldAI\.venv\Scripts\Activate.ps1
  ```

Always inspect the actual local repository before assuming that the original
environment or the GitHub source is unchanged.

### Original RAG 9.2.8 blocker and correction

At project start, the inspected GitHub main commit was
`8b490f8a8451e5ee7481f13842bffb819afa4239`. The focused command was:

```powershell
python -m pytest .\tests\test_recovery_evidence_service.py -q
```

The reported output was `.........................F...FFFF` (five failures). The
reported Pydantic error was `unreadable_documents.0` followed by “Input should
be a valid dictionary or instance of UnreadableDocument”. The root cause was
duplicate declarations in `backend/app/schemas/recovery_evaluation.py` for:

- `InvalidSupplierDocument`;
- `EvidenceCoverage`;
- `UnreadableDocument`.

The first `EvidenceCoverage` captured one `UnreadableDocument` class, while a
later declaration rebound the module-level name. The evidence service imported
the later class, producing a Pydantic class-identity mismatch. Duplicate
imports also existed in `backend/app/schemas/recovery_evidence.py`.

The required correction was to inspect local files first, leave exactly one
declaration of each model, make `EvidenceCoverage` and `EvidenceService` use
the same model classes, preserve coverage validators, review
`ValidationError` isolation, reject partial extraction when any chunk is
malformed, and preserve all other valid supplier documents when one is
unreadable. The conversation also referenced an optional
`SupplyShieldAI_RAG_9_2_8_Fix.zip`; it was to be inspected before use and the
local repository remained the source of truth.

### Original RAG 9.2.8 acceptance invariants

- Parent document ID is a non-empty string.
- Chunks are a list and every chunk is a dictionary.
- Every chunk ID is a non-empty string and its document ID matches the parent.
- Filename is a non-empty string.
- Content is a string; an empty string is allowed.
- Page number, when supplied, is a positive integer; booleans are not valid
  page numbers.
- One malformed chunk makes the entire document unreadable.
- Malformed content must not be silently coerced to an empty string.
- Documents with no chunks are counted separately from unreadable documents.
- Invalid supplier evidence is isolated and reported.
- Unexpected exceptions are not swallowed.
- Other valid supplier documents are still extracted.

Coverage categories are mutually exclusive: identified supplier documents,
documents without chunks, and unreadable documents. Invalid supplier documents
are a subset of identified supplier documents. The coverage invariants are:

- scanned documents cannot exceed indexed documents;
- identified supplier documents and empty documents cannot exceed scanned
  documents;
- supplier, empty, and unreadable categories together cannot exceed scanned
  documents;
- the complete-scan flag matches the actual counts;
- invalid supplier IDs and unreadable document IDs are unique; and
- invalid and unreadable document IDs do not overlap.

### Approved business rules and protected areas

These rules were approved before implementation and remain non-negotiable:

- Below-MOQ is `CONDITIONAL`.
- Unspecified expedited availability is `CONDITIONAL`.
- Standard and expedited delivery are evaluated independently.
- An LLM may explain results but never decide recovery feasibility.
- Supplier facts remain separate from interpretation.
- Only `INDEXED` documents count as current RAG evidence.
- Never infer inventory, capacity, stock, supplier willingness, confirmed
  dispatch dates, or guarantees.
- Supplier-dependent conditions require human review and supplier confirmation.
- The existing synthetic recovery simulator and existing APIs must be
  preserved unless an explicit migration plan is approved.
- Do not modify the GDELT pipeline, Human Review rules/decisions, existing
  recovery business rules, or simulator behavior as an unrelated change.

### Original test ladder and reporting requirement

The original verification order was focused evidence tests, related evidence
and API tests, recovery evaluation tests, and finally the complete tree:

```powershell
python -m pytest .\tests\test_recovery_evidence_service.py -q
python -m pytest .\tests\test_recovery_evidence_models.py .\tests\test_recovery_evidence_service.py .\tests\test_recovery_evaluation_api.py -q
python -m pytest .\tests\test_recovery_evaluation_service.py -q
python -m pytest -q
```

The actual filenames must be checked before running commands. A test may only
be called passed after its output has been executed and inspected. Each test
report must include the test name, purpose, command, expected result, actual
result, and status (`PASSED`, `FAILED`, `BLOCKED`, or `NOT TESTED`).

### Original scope expectations after 9.2.8

Before each milestone, the team was required to read the existing RAG records,
inspect the current service/repository architecture, reuse existing
components, identify missing functionality, and write a short milestone plan.
The expected areas were extraction hardening, evidence/provenance and policy
validation (9.3), deterministic independent standard/expedited constraint
evaluation (9.4), indexed retrieval and traceability (9.5), evidence-backed
explanations and consistent traceable APIs (9.6), full regression and real-data
validation (9.7), and proposed production-readiness, reliability, integration,
and final-validation scope for 9.8–10.0. Material business-rule expansion
required user approval.

### Original Agentic scope and safety rules

The intended Agentic platform responsibilities were risk monitoring,
disruption intelligence, supplier evidence analysis, risk assessment, recovery
scenario preparation, mitigation recommendations, evidence-backed
explanations, human approval workflows, and execution traceability. Agents must
not bypass deterministic recovery rules or human approval, and autonomous
supplier commitments or external actions require explicit authorization.

### Original local-work and delivery rules

- Inspect and modify the local repository only within the agreed scope.
- Do not push or commit to GitHub, modify GitHub `main`, merge a PR, or deploy
  without explicit user authorization.
- Preserve a local feature branch or clean working backup before substantial
  changes; never use destructive Git operations.
- Never delete user data, reset databases, overwrite production data, or delete
  backups without approval.
- Do not install packages without explaining why they are necessary first.
- Do not change environment secrets or refactor unrelated modules.
- Use small, reviewable changes and preserve working behavior.

The original delivery request was complete code, tests, documentation,
configuration examples, installation instructions, and a test report, with a
milestone ZIP when useful. It explicitly excluded `.venv`, `__pycache__`,
databases, `.env` files, secrets, and unnecessary backups. One early line also
mentioned including `.pytest_cache`; the later exclusion is the safer and
current release rule, so generated caches must not be packaged.

The user’s working preference is complete files, exact paths, clear PowerShell
commands, practical expected results, minimal unnecessary questions, and no
claims without evidence. The historical first action was to inspect status and
the three 9.2.8 source files, compare tests, fix the blocker, run focused
tests, and then run related regressions. That work is now represented by the
verified milestone records below.

## 4. Product purpose and approved workflow

### Product

**SupplyShield AI — Autonomous Supply Chain Risk & Recovery Platform**

The product helps operators identify external disruption signals, connect them
to supply-chain entities, retrieve supporting supplier evidence, evaluate
recovery options, and present explainable recommendations for human review.

### Approved workflow

```text
Risk detection
    -> impact analysis
    -> RAG-based evidence retrieval
    -> deterministic recovery-option comparison
    -> validation and reporting
    -> optional Agentic coordination/recommendation
    -> mandatory human approval before any future action
```

### Core principle

This is decision support, not an autonomous authority for unverified actions.

- Facts must come from source data or validated calculations.
- Missing inventory, capacity, willingness, dispatch dates, guarantees, or
  delivery information must remain missing.
- Similarity/distance is diagnostic metadata, not feasibility confidence.
- Recommendations must not alter deterministic outcomes.
- Future explanation generation may use an LLM only after deterministic results
  exist; it must not decide feasibility.

## 5. Current architecture

### Backend layers

```text
FastAPI routes
    -> dependencies and service factories
        -> domain services
            -> repositories and persistence
                -> SQLite / ChromaDB / GDELT database / source files
```

Important backend areas:

- `backend/app/api/routes/` — HTTP contracts.
- `backend/app/services/recovery/` — evidence extraction and deterministic
  recovery evaluation.
- `backend/app/services/rag/` — chunking, embeddings, indexing, retrieval,
  reconciliation.
- `backend/app/services/gdelt/` — ingestion, classification, relevance,
  content quality, context, incident extraction, and impact assessment.
- `backend/app/services/agentic_workflow_service.py` — initial approval-gated
  Agentic workflow.
- `backend/app/repositories/` — SQLite, GDELT, RAG, correlation, auth, and
  Agentic trace persistence.
- `backend/app/schemas/` — Pydantic contracts for APIs, evidence, recovery,
  auth, retrieval, and Agentic state.
- `backend/app/core/observability.py` — JSON logs, request IDs, response timing.
- `backend/app/core/readiness.py` — read-only SQLite/vector-store readiness.

### RAG flow

```text
Document upload
    -> extraction/original-file storage
    -> text extraction
    -> chunking
    -> SQLite document/chunk persistence
    -> Ollama embedding (nomic-embed-text)
    -> ChromaDB vector storage
    -> indexed lifecycle/reconciliation
    -> retrieval
    -> EvidenceService validation and provenance
    -> RecoveryEvaluationService
    -> evidence-backed API response
```

SQLite is authoritative for document and chunk identity. Only `INDEXED`
documents can contribute current recovery evidence. ChromaDB similarity and
distance values are retained as diagnostics and do not decide feasibility.

### Agentic flow

```text
AgentRunRequest
    -> AgenticWorkflowService
        -> EvidenceService / RecoveryEvaluationService
        -> deterministic outcome + source references
        -> recommendation preparation only
        -> WAITING_FOR_APPROVAL
            -> human APPROVE => COMPLETED
            -> human REJECT  => CANCELLED
```

The Agentic repository persists ordered run steps, evidence references,
recommendations, and approval decisions. It does not store credentials or full
source documents and does not execute external actions.

## 6. Milestone continuity

### RAG 9.2.8 acceptance baseline — verified

The correction established the acceptance baseline for evidence validation:

- Parent document IDs must be non-empty strings.
- Chunks must be dictionaries with valid IDs, parent identity, filename, string
  content, and valid optional page numbers.
- Any malformed chunk makes the whole document unreadable; partial extraction
  is not allowed.
- Empty-chunk documents are counted separately from unreadable documents.
- Invalid supplier documents are isolated while valid supplier documents remain
  usable.
- Coverage categories and IDs are mutually exclusive and internally consistent.
- Duplicate model declarations were removed so Pydantic class identity remains
  stable.

The focused and complete test evidence is recorded in
`reports/RAG_9_2_8_TEST_REPORT.md` and the requirements register.

### RAG 9.3 — Evidence extraction and validation — verified

Purpose: prevent malformed, ambiguous, stale, or untraceable source data from
being silently coerced.

Implemented behavior:

- Validates document/chunk structure before field extraction.
- Rejects partial extraction on malformed documents.
- Preserves document ID, chunk ID, filename, page, and source text for each
  extracted fact.
- Validates policy metadata.
- Represents missing, ambiguous, and conflicting values explicitly.
- Isolates invalid supplier documents.
- Never infers absent facts.

Main files:

- `backend/app/services/recovery/evidence_service.py`
- `backend/app/schemas/recovery_evidence.py`
- `backend/app/schemas/recovery_evaluation.py`
- `backend/tests/test_recovery_evidence_service.py`

Recorded evidence included 56 evidence/model tests, 86 recovery/evidence/API
tests, and complete regression runs.

### RAG 9.4 — Deterministic recovery evaluation — verified

The existing `RecoveryEvaluationService` remains the single authority.

Rules include:

- Standard and expedited delivery are evaluated independently.
- Material, unit, region, lead time, MOQ, and availability are explicit
  constraints.
- Outcome precedence is deterministic: hard failure, insufficient evidence,
  conditional, then feasible.
- Below-MOQ is `CONDITIONAL`, not automatically infeasible.
- Unspecified expedited availability is `CONDITIONAL`.
- Supplier-dependent conditions require human confirmation.
- No stock, capacity, willingness, dispatch date, or guarantee is inferred.

No second evaluator was created and no business rules were moved into the
frontend or Agentic layer.

### RAG 9.5 — Retrieval integration — verified

- SQLite document lifecycle is authoritative.
- Only `INDEXED` documents are current evidence.
- Source document/chunk identity is preserved through retrieval and extraction.
- Similarity/distance is diagnostic only.
- Missing/stale retrieval data produces an explicit coverage warning instead of
  fabricated supplier facts.
- Existing idempotent document-scoped re-index behavior remains intact.

### RAG 9.6 — Evidence-backed explanations and API — verified

The recovery response contract exposes scenario, coverage, suppliers, modes,
constraints, outcomes, explanations, required actions, missing information, and
source references. Facts, interpretations, missing evidence, and human
confirmations remain separate. HTTP/API compatibility was preserved.

### RAG 9.7 — Testing and real-data validation — verified

The project recorded focused, related, complete, integration, and real-data
validation. Current indexed supplier data was scanned without invented facts:

- 3 indexed documents scanned.
- 3 supplier documents identified.
- Standard outcomes: all `INFEASIBLE`.
- Expedited outcomes, in document order: `CONDITIONAL`,
  `INSUFFICIENT_EVIDENCE`, `CONDITIONAL`.

The records distinguish product failures from environment blockers such as
pre-existing `.pyc` permission errors.

### RAG 9.8 — Production readiness — verified operational slice

Implemented:

- Structured JSON logging.
- Safe request correlation IDs via `X-Request-ID`.
- `X-Response-Time-Ms` response timing header.
- Redaction-safe logging that does not log request bodies, credentials, or full
  document contents.
- Read-only readiness checks for SQLite and vector-store paths.

Deferred until a deployment target is chosen:

- Deployment-specific metrics/exporters/alerting.
- Environment-specific secret management and network policy.
- Service-specific retry policies beyond existing retry-safe behavior.

### RAG 9.9 — Integration and reliability — verified

Implemented:

- Read-only SQLite/vector chunk reconciliation.
- `CONSISTENT` or `DRIFT_DETECTED` status.
- Missing/orphan chunk IDs.
- No automatic repair or deletion.
- Compatibility-preserving idempotent re-index behavior.

Deferred:

- Automatic vector repair/re-index orchestration.
- External-service timeout budgets and deployment retry policies.
- Multi-store rollback.

### RAG 10.0 — End-to-end architecture and validation — verified

The final RAG boundary covered an end-to-end contract from indexed supplier
document through evidence extraction, deterministic recovery evaluation, API
serialization, and source references. The end-to-end test became the gate before
Agentic work.

The architecture decision is to prefer the existing Angular/FastAPI system and
not create a second React application without a documented capability gap.

## 7. Agentic AI continuity

The initial Agentic workflow was added after the RAG 10.0 boundary stabilized.

Requirements:

- Reuse `RecoveryEvaluationService` as the only feasibility authority.
- Persist run status, ordered steps, evidence references, recommendations, and
  approval decisions.
- Keep facts and deterministic evaluation separate from recommendations.
- Stop every run at `WAITING_FOR_APPROVAL`.
- Require explicit human approval or rejection before terminal completion.
- Do not execute external supplier, purchasing, logistics, or communication
  actions.

Current API:

- `POST /api/agentic/runs` — prepare a recovery proposal.
- `GET /api/agentic/runs` — list traces.
- `GET /api/agentic/runs/{run_id}` — inspect one trace.
- `POST /api/agentic/runs/{run_id}/approval` — record approval/rejection.

Next controlled increments after the combined decision-case slice:

1. Run the populated manual flow and verify that the Agentic drawer shows the
   GDELT incident, operational assessment, and supplier-policy evidence in one
   persisted trace.
2. Add explicit human-review task records and assignment metadata.
3. Add approved exposure/severity/routing and five/ten-day recovery rules;
   current `UNASSESSED` values must remain visible until those rules exist.
4. Add optional local explanation generation only after deterministic results
   exist; broader monitoring/task/tool capabilities remain later work.

## 8. Frontend continuity

### Angular routes

- `/dashboard` — Executive Dashboard.
- `/intelligence` — Global Intelligence.
- `/content-quality` — Content Quality Workbench.
- `/risk-management` — Risk Management.
- `/documents` — Knowledge & Documents.
- `/supplier-intelligence` — Supplier Intelligence.
- `/recovery-planning` — Recovery Planning.
- `/agentic-control-centre` — Agentic Control Centre.
- `/operations` — Operational Supply Chain.

### Implemented operator surfaces

- **Executive Dashboard:** API-backed summary cards, inventory/risk/intelligence/
  incident/pipeline/source indicators, SVG icons, data-aware zero/unavailable
  states, and operational overview.
- **Global Intelligence:** Global events, source articles, relevance
  assessment, persisted incident list/detail evidence, purpose explanation,
  current-page geographic coverage based only on actual returned event
  country/coordinate data, and an operator-triggered live GDELT sync followed
  by visible classification, relevance, article fetch/context, impact, and
  incident-extraction stages.
- **Content Quality:** persisted article-quality assessments, filters, rule
  version, table records, and inspection drawer/modal.
- **Risk Management:** incident-to-operation assessment list/detail view,
  evidence, run assessment form, confirmation gate, and result summary.
- **Knowledge & Documents:** upload PDF/DOCX/TXT/Markdown, search indexed
  evidence, chunk, index, inspect, and reconciliation.
- **Supplier Intelligence:** registered/indexed/attention counts, source health,
  and reconciliation inspection.
- **Recovery Planning:** material/quantity/unit/destination/deadline inputs and
  deterministic standard/expedited outcome cards with constraints,
  confirmations, and missing information.
- **Agentic Control Centre:** proposal preparation, trace history, evidence
  coverage, persisted GDELT incident and operational assessment context,
  combined decision-case status, recommendations, approval/rejection with a
  human comment, and no external action. It repeats the deterministic recovery
  evaluation and blocks approval when the joined case is not ready; approved
  scoring, post-approval consequences, and LLM assistance are not yet
  implemented.
- **Operational Supply Chain:** read-only operational model view for suppliers,
  inventory, shipments, source validation, freshness, dataset hash, and open
  operational risk signals. The current sample is intentionally labeled
  `LOCAL_SAMPLE` and `STALE`; it is not live-data integration.

### Approved frontend visual contract

The global theme tokens live in `frontend/src/styles.scss`:

- App background `#080E1A`.
- Shell/sidebar `#0D1626`.
- Surface `#111C2E`.
- Elevated surface `#172338`.
- Hover `#1E293B`.
- Border `#243247`; strong border `#334155`.
- Primary `#2563EB`; intelligence `#38BDF8`; success `#2DD4BF`; AI `#A78BFA`;
  warning `#FBBF24`; danger `#F87171`.
- Primary text `#F8FAFC`, secondary `#94A3B8`, muted `#64748B`.
- Inter with system fallbacks; no external Google Font request.

Shell decisions:

- Sidebar expanded width 248px; collapsed width 64px.
- Header height 56px, with mobile adjustment.
- Sidebar collapse is persisted under `supplyshield.sidebar.collapsed`.
- Navigation is grouped into Overview, Intelligence, Recovery & Evidence, and
  Governance.
- Header context is derived from the active route.
- Mobile uses a drawer-compatible navigation path.

The shared dark component contract standardizes buttons, inputs, selects,
tables, status badges, metric cards, notices, drawers, modals, and native file
controls across all implemented routes. This is tracked as requirement FE-007.

### Frontend verification

- `npm run build` passes with existing component-style budget warnings.
- `npm test -- --watch=false` passes 4 tests.
- Local frontend server has been run at `http://127.0.0.1:4200`.
- Local backend has been run at `http://127.0.0.1:8001`.
- HTTP smoke checks returned 200 for the frontend and the previously checked
  dashboard, risk, GDELT summary, incidents, and events APIs.
- Browser-level visual QA is not yet a formal automated gate. The supplied
  screenshots were used as the visual review evidence.

## 9. Backend API map

All routers are mounted under `/api` in `backend/app/main.py`.

### Health/auth

- `GET /api/health`
- `GET /api/health/ready`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `GET /api/auth/users` (admin role)
- `POST /api/auth/users` (admin role)
- `PATCH /api/auth/users/{user_id}/role` (admin role)
- `PATCH /api/auth/users/{user_id}/active` (admin role)
- `GET /api/auth/audit` (admin role)

Business routers require an active bearer token by default. Agentic approval
also requires `ADMIN` or `DOMAIN_EXPERT`; an `ANALYST` may inspect but cannot
approve or reject a run. The Step 1B manual security checklist is recorded in
`docs/production/STEP-1B-API-AUTHORIZATION-AND-ADMIN-LIFECYCLE.md`.

### Operational supply chain

- `GET /api/operations/summary`
- `POST /api/operations/refresh`
- `GET /api/operations/suppliers`
- `GET /api/operations/inventory`
- `GET /api/operations/shipments`
- `GET /api/operations/purchase-orders`

These routes require an authenticated bearer token. The service is read-only:
it validates required collections, duplicate IDs, and cross-entity references,
then reports freshness and a snapshot hash. It does not infer missing facts,
repair records, place orders, or change inventory. The source is
`data/interim/operational-sample.json` until Step 3 adds approved open/free
adapters.

### Dashboard/risk

- `GET /api/dashboard/summary`
- `GET /api/risks`
- `GET /api/risks/{risk_id}`
- `POST /api/incident-risks/assessments/run`
- `GET /api/incident-risks/assessments`
- `GET /api/incident-risks/assessments/{assessment_id}`
- `GET /api/incident-risks/summary`

### Recovery

- `GET /api/recovery/strategies`
- `POST /api/recovery/simulate`
- `POST /api/recovery/evaluate`

### Documents/RAG

- `POST /api/documents/upload`
- `GET /api/documents`
- `GET /api/documents/{document_id}`
- `POST /api/documents/{document_id}/chunk`
- `GET /api/documents/{document_id}/chunks`
- `GET /api/documents/{document_id}/index/reconciliation`
- `POST /api/documents/{document_id}/index`
- `GET /api/documents/index/status`
- `POST /api/documents/search`

### GDELT intelligence

The GDELT router provides summary, pipeline summary, events, articles,
relevance, ingestion, classification, assessment, article fetching/content,
quality, context, incident extraction, incident summaries/runs, and incident
detail endpoints. The exact route decorators are in
`backend/app/api/routes/gdelt.py`; do not recreate contracts in the frontend.

### Agentic

See the Agentic section above. The approval API changes state only after a
human decision and never performs an external operation.

## 10. Data and persistence

Important local data paths:

- `data/external/gdelt/gdelt_intelligence.db` — GDELT intelligence database;
  tracked through Git LFS.
- `data/external/gdelt/extracted/20261114.export.CSV` — extracted GDELT input.
- `data/external/gdelt/raw/20261114.export.CSV.zip` — raw GDELT archive.
- `data/rag/database/documents.db` — RAG document/chunk metadata.
- `data/rag/originals/` — uploaded/original supplier documents.
- `data/rag/extracted/` — extracted text.
- `data/rag/sample_documents/` — sample supplier policies.
- `data/rag/vector_store/` — ChromaDB persistence, including
  `chroma.sqlite3` and vector index files.
- `data/reference/recovery-policy.json` — deterministic recovery policy.
- `data/interim/operational-sample.json` — operational sample data.
- `data/application/` — runtime authentication database location.

Important data rules:

- SynDelay is synthetic and must not be represented as real operational data.
- Never commit credentials, API keys, JWT secrets, LangSmith keys, or private
  document contents.
- Running full tests may modify tracked ChromaDB state; inspect and clean data
  diffs before any commit/deployment.
- Do not destructively reset databases or delete data without explicit approval.

## 11. Verification history

Recorded test counts changed as the test tree expanded. Do not compare counts
without their milestone context:

- RAG 9.2.8 baseline: 487 complete-tree tests recorded before later additions.
- RAG 9.3–9.5 regression: 494 passed, with dependency/cache warnings.
- RAG 9.8–10.0 final operational/end-to-end record: 502 passed, with three
  dependency/cache warnings.
- Current backend verification after Step 2: 500 passed, with two dependency
  warnings.
- Current focused operational verification: 6 passed.
- Current focused authorization verification: 25 passed.
- Frontend latest verification: production build passed with style-budget
  warnings; Angular tests passed 4/4.

The separate Parv PR reports 468 passed and 6 failed on its own evaluation
branch/base context. That is not the current project's release baseline.

## 12. Documentation map and maintenance rules

Primary continuity:

- `docs/PROJECT_KNOWLEDGE_AND_ROADMAP.md` — product, architecture, roadmap,
  decisions, and chronological log.
- `docs/PROJECT_HANDOVER_FOR_TEAMMATE.md` — this complete handoff.
- `docs/rag-milestones/REQUIREMENTS-REGISTER.md` — requirement source of truth.
- `docs/rag-milestones/RAG-9.3-...` through `RAG-10.0-...` — milestone records.
- `docs/frontend/FRONTEND-INTEGRATION-IMPLEMENTATION.md` — Angular/API log.
- `docs/agentic/AGENTIC-PLATFORM-IMPLEMENTATION.md` — Agentic log.
- `reports/RAG_9_2_8_TEST_REPORT.md` — 9.2.8 verification.
- `docs/features/global-intelligence/article-content-investigation.md` — GDELT
  article-content investigation design.

Required update behavior:

1. Review requirements before coding.
2. Record scope and acceptance criteria before a milestone change.
3. Implement without changing approved business rules accidentally.
4. Run verification and record actual commands/results.
5. Update milestone record, requirements register, roadmap, and relevant
   frontend/Agentic logs in the same session.
6. Keep planned, implemented, verified, deferred, and blocked states distinct.
7. Never claim a test or deployment without executing it.

## 13. Current Parv PR review state

PR: [Nitrick/SupplyShieldAI#1](https://github.com/Nitrick/SupplyShieldAI/pull/1)  
Author: `Parv987`  
Branch: `parv/evals-and-bom-fix`  
Head recorded during review: `9c164b7572eb82bc42b32ac13b28b02a895d6708`  
Status: open; not merged; no deployment performed.

The PR changes 16 files and adds:

- A deterministic eval package under `backend/evals/`.
- 17 risk cases, 24 recovery cases, and 25 extraction cases.
- A pytest gate for the three suites.
- Optional LangSmith tracing/experiments.
- BOM stripping in `EvidenceService`.
- `backend/.env.example` and `langsmith` in `backend/requirements.txt`.
- `parv_changes.md`.

Review findings:

- The mandatory change log is lowercase `parv_changes.md`, while the user
  referred to `PARV_changes.md`; confirm the intended case because GitHub is
  case-sensitive even if Windows is not.
- The log currently says it may be deleted after merge; the project requirement
  is to retain change documentation permanently.
- The PR contains no Streamlit app, Streamlit pages, deployment manifest, or
  environment-specific startup contract.
- The log itself reports six full-suite failures and no GitHub Actions workflow
  results were available during review.
- `backend/requirements.txt` does not contain `chromadb`, although the backend
  imports it. The evaluation runner also needs `python-dotenv`; dependency
  manifests need consolidation for the chosen deployment.
- The evaluation runner loads `backend/.env` during import. LangSmith tracing
  must be explicitly opt-in so ordinary tests cannot unexpectedly emit traces
  or expose data.
- The PR base is `8b490f8`, while the current local `main` is
  `35fe8a16eea6aec9f6cacdebf424e69f4ca83779`; reconcile and review the final
  diff against current `main` before merge.
- Current GitHub check diagnostics returned no checks or status entries for
  the PR head, so the PR's test claims have no current CI check evidence.

Recommendation: do not merge or deploy the PR until these issues are addressed
and the deployment target is chosen.

## 14. Demo deployment assessment

The user has confirmed Streamlit as the intended IIT Roorkee demo platform.
The application is deployable after its UI and runtime are adapted. The
recommended Streamlit path keeps FastAPI as the API/business-logic boundary
and builds Streamlit pages that call the deployed API. Deploying the API first
and configuring the frontend with its public URL is a valid integration
approach; the frontend must also be hosted in a way that matches its framework.

The reviewed options, current platform limits, required code/configuration
changes, PR #1 deployment relevance, and preparation sequence are recorded in
`docs/production/DEMO-DEPLOYMENT-OPTIONS.md`. Git LFS is supported by Streamlit
Community Cloud according to its current file-organization documentation; the
tracked GDELT database is still a historical local snapshot, not a live feed.

No merge or deployment has been performed. Streamlit is selected as the demo
platform; the API/data hosting arrangement still needs implementation. The
user requested feasibility first and still requires a separate approval before
an external deployment action.

## 15. Exact next sequence

### Phase 1 — continuity and review

- Give this file and the linked docs to the teammate AI.
- Ask the teammate to preserve the architecture and safety rules.
- Review Parv PR #1 against current `main`; do not merge yet.
- Retain and update `parv_changes.md` as a mandatory deployment/change log.

### Phase 2 — release corrections

- Complete the manual Step 2 operational-data checklist and record the result:
  `docs/production/STEP-2-OPERATIONAL-SUPPLY-CHAIN-MODEL.md`.
- Confirm the current local source remains visibly `LOCAL_SAMPLE` and `STALE`;
  do not describe it as live data.
- After Step 2 acceptance, implement Step 3 open/free live-data adapters with
  licensing, provenance, freshness, validation, and failure-state records.
- Decide whether Parv's eval package belongs in the current mainline.
- Add missing runtime dependencies to the correct deployment manifest.
- Make LangSmith tracing explicit and opt-in.
- Resolve or formally accept the six failing tests.
- Re-run the complete current backend/root regression tree.
- Re-run frontend build/tests and API smoke checks.
- Clean accidental database/generated-file changes before commit.

### Phase 3 — deployment preparation

- Choose Angular + FastAPI or Streamlit.
- Define environment variables and secret storage without committing secrets.
- Define persistent storage for GDELT, SQLite, ChromaDB, uploads, and auth.
- Define Ollama/embedding strategy.
- Add deployment-specific health/readiness/smoke checks.
- Update the requirements register and deployment section of this handover.

### Phase 4 — deployment authorization

- Present the final deployment plan, target, dependencies, secrets needed,
  risks, and verification checklist to the user.
- Ask explicitly for permission to deploy.
- Only after approval, execute the deployment.
- Record the deployed URL/version, commit SHA, environment, checks, rollback
  path, and any limitations in Markdown.

## 16. Instructions for the teammate AI

Start by reading, in this order:

1. `docs/PROJECT_HANDOVER_FOR_TEAMMATE.md`
2. `docs/PROJECT_KNOWLEDGE_AND_ROADMAP.md`
3. `docs/rag-milestones/REQUIREMENTS-REGISTER.md`
4. The relevant RAG milestone record.
5. `docs/frontend/FRONTEND-INTEGRATION-IMPLEMENTATION.md` or
   `docs/agentic/AGENTIC-PLATFORM-IMPLEMENTATION.md` for frontend/Agentic work.
6. `parv_changes.md` from Parv's PR when reviewing that PR.

The teammate AI must:

- Preserve existing user changes and avoid destructive reset/checkout commands.
- Never merge a PR or deploy without explicit user authorization.
- Keep deterministic recovery logic as the authority.
- Keep Agentic work approval-gated and action-free.
- Keep evidence provenance and missing/ambiguous/conflicting states explicit.
- Treat synthetic operational data as synthetic.
- Update Markdown records alongside code.
- Distinguish observed facts, test evidence, assumptions, blockers, and plans.
- Ask before expanding scope from Angular/FastAPI to a Streamlit migration.

## 17. Handoff acceptance checklist

- [x] Product purpose and safety boundary documented.
- [x] User sequence and design decisions documented.
- [x] RAG 9.2.8–10.0 flow documented.
- [x] Agentic workflow and approval boundary documented.
- [x] Frontend routes, visual contract, and design history documented.
- [x] Backend API map and persistence paths documented.
- [x] Verification history and test-count context documented.
- [x] Requirements/log locations documented.
- [x] Parv PR review status and blockers documented.
- [x] Streamlit versus Angular/FastAPI deployment decision documented.
- [x] Explicit deployment-approval gate documented.
- [ ] Current deployment target selected by the user.
- [ ] Deployment-specific dependencies, secrets, storage, and smoke checks
  implemented and verified.
- [ ] User explicitly authorizes deployment.

## 19. 29 November 2026 — Live source and explainable decision handoff

### Scenario status for the current demo

| Scenario | Current state | What the user can see/do | Remaining gap |
| --- | --- | --- | --- |
| Live GDELT event intake | IMPLEMENTED — manual verification pending | Sync one current public GDELT 2.0 export; see export slot, source URL, checksum, inserted/duplicate/rejected rows, and persisted status | Actual network sync and subsequent populated UI review still need to be run locally |
| Event classification | IMPLEMENTED | Run the deterministic classification stage and inspect counts/results | Rule policy remains deterministic and versioned; no AI classification yet |
| Article relevance | IMPLEMENTED | Assess source articles and see `POTENTIAL_RELEVANCE`, `INSUFFICIENT_EVIDENCE`, or `NOT_SUPPLY_CHAIN_RELEVANT` | Manual populated review pending |
| Article fetch and content quality | IMPLEMENTED | Fetch source content, inspect fetch status/quality, and block low-quality content from extraction | External sites can fail; retry/failure UX needs manual acceptance |
| Context and incident effect | IMPLEMENTED | Analyze context, extract incidents, and inspect the impact outcome, confidence, categories, reason codes, excerpts, and limitations in the incident drawer | Broader corroboration and richer provider-independent impact sources remain future work |
| Incident-to-supplier/product/location/shipment link | IMPLEMENTED — manual verification pending | Risk detail shows exact match type, strength, rule version, matched attributes, explanation, and operational evidence | Approved exposure/severity scoring is not yet defined; a match is not proof of damage |
| Risk → Recovery scenario | IMPLEMENTED as context bridge | Carry incident, assessment, matched asset, explanation, and evidence count into Recovery Planning while entering quantity, destination, and required-by days explicitly | Approved route/date recovery recommendation remains open |
| Knowledge & Documents RAG | IMPLEMENTED | Upload → validate → chunk → inspect → index → reconcile/status → retrieve supplier-policy evidence | Live supplier document feed, richer document review, and user manual acceptance remain |
| Recovery evaluation | IMPLEMENTED | Compare standard/expedited options against indexed supplier facts and show missing/ambiguous evidence | Full risk-aware routing, date-window, and five/ten-day decision outputs remain |
| Agentic Control Centre | IMPLEMENTED as governed joined case | Persist trace, GDELT incident, operational assessment, supplier evidence, recommendations, and stop at role-authorized human approval; block approval when the case is not ready | Approved scoring, human decision consequences, and post-approval plan remain |
| Human approval | IMPLEMENTED as a gate | ADMIN/DOMAIN_EXPERT approve or reject with a required comment | Approval records a decision only; it deliberately executes no external action |

### Exact current manual test sequence

1. Start the API with `run_local_api.ps1`, sign in, and open Global
   Intelligence.
2. Click **Sync live export**. Expect a success or a clear persisted failure;
   inspect the latest export timestamp, checksum/provenance, and row counts.
3. Run **Classify events**, **Assess relevance**, **Fetch article content**,
   **Analyze article context**, and **Extract incident batch** in that order.
   After each action, confirm the notice, stage count, and last-operation
   result change without a full-page reload.
4. Open **Incidents → Inspect**. Confirm the drawer shows source evidence and
   the content-validation/impact assessment. It should state why the incident
   was saved and what limitations remain.
5. Open Risk Management, run the incident-risk assessment, inspect a result,
   and verify the **Why this asset is linked** section names the entity, rule,
   strength, matched attributes, and evidence. `UNASSESSED` exposure/severity
   is expected until the scoring policy is approved.
6. Use **Carry this assessment into Recovery Planning**. Confirm the incident,
   matched asset, correlation explanation, and evidence count are visible;
   enter the recovery scenario explicitly and evaluate it.
7. Upload/chunk/index a supplier policy document, inspect its reconciliation,
   run the recovery evaluation, and open Agentic Control Centre. Confirm the
   trace contains the GDELT incident, operational assessment, supplier
   evidence coverage, and combined decision-case status. The local empty
   database must report `UNLINKED` rather than pretending the case is complete.
8. Decide only as ADMIN or DOMAIN_EXPERT with a reason. Confirm that approval
   is accepted only for `READY_FOR_HUMAN_REVIEW`; rejection remains available
   for an authorized reviewer, and neither result executes an external action.

### Verification record

- Full backend suite: `505 passed, 2 warnings`.
- Frontend unit suite: `4 passed`.
- Angular production build: passed; existing Intelligence and Agentic SCSS
  style-budget warnings remain.
- Focused live/incident/API suite after the final changes: `39 passed`.
- Actual live network sync and populated browser walkthrough are not claimed
  complete until the user runs the manual sequence above.

### Implementation files added or changed in this slice

- `backend/app/services/gdelt/live_ingestion_service.py`
- `backend/app/services/gdelt/ingestion_service.py`
- `backend/app/services/gdelt/normalization_service.py`
- `backend/app/repositories/gdelt/gdelt_repository.py`
- `backend/app/repositories/gdelt/incident_repository.py`
- `backend/app/api/routes/gdelt.py`
- `frontend/src/app/features/intelligence/`
- `frontend/src/app/features/risk-management/`
- `frontend/src/app/features/recovery-planning/`
- `frontend/src/app/features/agentic-control-centre/`
- `docs/rag-milestones/REQUIREMENTS-REGISTER.md`
- `docs/production/OPEN-SOURCE-STEPWISE-IMPLEMENTATION-PLAN.md`
- `docs/production/API-REFERENCE-AND-WORKFLOW-GUIDE.md`
- `README.md`

## 20. 29 November 2026 — Research Copilot merge repair and handoff

The `ResearchCopilot` branch was merged with its mainline history, but the
merge accepted older versions of ten overlapping files. The result included
duplicate Intelligence code, malformed service expressions, missing Agentic
state, and missing standalone Angular imports. The complete workflow versions
were restored for Global Intelligence, Risk Management, Recovery Planning,
Agentic Control Centre, the intelligence service, and the incident-risk
service. The new co-pilot route and provider configuration were retained.

The co-pilot implementation is bounded:

- `POST /api/research/chat` is authenticated by the business-route boundary;
- it retrieves up to six `INDEXED` supplier-document chunks and/or GDELT DOC
  article metadata;
- it uses OpenRouter workspace configuration or personal OpenRouter/OpenAI/
  Anthropic credentials and returns the selected model name;
- internal sources are `[I#]`, public metadata is `[P#]`, and missing source
  states are returned explicitly;
- it never replaces deterministic incident-risk/recovery rules or executes an
  external action.

The Settings page stores personal provider keys encrypted in the auth database
using `PLATFORM_CONFIG_ENCRYPTION_KEY`. The local launcher creates and reuses
that key alongside `AUTH_JWT_SECRET`. The Research Copilot page does not store
personal API keys in browser storage; it uses saved backend configuration or a
one-request key.

Required documentation is split by concern:

- `docs/features/RESEARCH-COPILOT.md` — behavior, provider/model matrix,
  security, API contract, and manual test.
- `docs/production/API-REFERENCE-AND-WORKFLOW-GUIDE.md` — route parameters,
  examples, status codes, persistence boundaries, and UI mapping.
- `README.md` — setup, model/provider configuration, demo boundary, and links
  for teammates.
- `docs/rag-milestones/REQUIREMENTS-REGISTER.md` — AI-002 status and change
  evidence.

Do not claim the co-pilot is local-only or free: the current provider path
calls the selected external model, while Ollama remains the local embedding
dependency for document indexing. Do not add LangChain/LangGraph or
multi-agent orchestration until the deterministic connected workflow and this
provider boundary are manually accepted.

### Verification after the merge repair

- Backend baseline before the co-pilot tests: `505 passed`.
- Current backend suite after the co-pilot route/provider and combined-case
  tests: `515 passed`.
- Frontend unit tests: `4 passed`.
- Angular production build: passed without component-style budget warnings
  after the Agentic evidence surface was included in the 14kB/16kB budget.
- The GDELT LFS database was hydrated from the already-present local LFS
  object and passed SQLite integrity checks. The managed shell could not run
  the Git LFS filter-process, so the database is recorded as a working-tree
  hydration artifact, not a source-code change.
- Actual provider connection, live GDELT network sync, and populated-browser
  walkthrough still require the manual sequence in the feature record.

### Visual and functional repair after the merge

The merge also exposed a second class of regressions: older styles and
templates had replaced the main-branch visual contracts even when the newer
controllers were still present. The repair restored the pipeline workbench
flex layout in Global Intelligence, the Agentic evidence/decision sections,
the Risk → Recovery handoff, the Operational Supply Chain parallel metrics and
shipment columns, and the Recovery → Agentic handoff. The new Copilot route
was retained.

The operational TypeScript model now declares the route, transport, date,
transit, schedule-variance, and route-coverage fields expected by the restored
template. The Agentic trace drawer is 1120px wide on desktop so evidence
coverage and supplier decisions remain usable. The Angular component-style
budget is 14kB warning / 16kB error to accommodate the approved
dark design without deleting its surfaces.

The recovery simulator's legacy `pipelines` import is lazy. This prevents a
router-import failure in test/deployment entry points that do not yet expose
the repository-root pipeline package; simulation behavior is unchanged when
the endpoint is called.

Verification after this repair: 511 backend tests passed, 4 frontend tests
passed, and the Angular production build passed. Manual browser validation
must start the API with `run_local_api.ps1` on port 8001, then verify each
page's first-load data, action notices, detail drawer, and cross-page handoff.

### Pipeline and Agentic disclosure refinement

The Global Intelligence workbench no longer prints a transient success strip,
raw operation JSON, and live-source provenance as unrelated page fragments.
After an action completes, the page shows a compact latest-operation status and
opens a closable wide drawer. The drawer explains what the stage did, presents
useful scalar counters first, and keeps the raw response behind a technical
disclosure. A persisted live snapshot remains available from the status bar or
after a pipeline action; it does not open automatically on every Intelligence
route load.

Agentic supplier results remain backed by the same deterministic evidence and
JSON contract, but each supplier and each standard/expedited delivery mode is
now collapsed by default. Reviewers expand only the result they need, with
source references and required follow-up still available inside the same dark
design system.

Verification after this refinement: Angular production build passed, 515
backend tests and 4 frontend tests passed. Manual acceptance must run one
pipeline action, close and reopen the result drawer, and expand every
supplier/mode plus the combined source panels on a populated Agentic trace.

### Combined GDELT, operations, and supplier decision case — 29 November 2026

The previous wrapper-only boundary is now extended by
`backend/app/services/agentic_decision_case_service.py`. When a request carries
persisted incident/assessment context, the service:

1. loads the incident from the GDELT SQLite register;
2. loads the incident-to-operations assessment and validates the IDs match;
3. enriches the Agentic trace with incident evidence, operational evidence,
   correlation, exposure, and persisted severity;
4. runs the deterministic supplier-policy evaluator and adds document/supplier
   coverage; and
5. exposes `decision_case` to the UI and approval API.

The Agentic service does not fetch GDELT again, invent a risk score, or infer a
route. If the local database has no extracted incidents/assessments, a direct
run is `UNLINKED`; this is why the current demo may show zero Risk Management
records even though the GDELT event/article tables are populated. A reviewer
may reject an unready proposal, but `APPROVE` is rejected until the combined
case is `READY_FOR_HUMAN_REVIEW`.

### Demo verification and ingestion hardening — 30 November 2026

The repaired demo branch was verified without changing `main`. Fresh local
admin login, all workspace routes, Intelligence tabs, document inspection and
retrieval, Agentic trace evidence, and browser-console checks passed. The
configured local GDELT snapshot produced 74,232 classified events and 13,850
article relevance assessments; a bounded fetch/analyze/extract run completed
with 23 of 25 article fetches successful and no confirmed incident in the
sampled content. Zero Risk Management records is therefore a valid current
data state, not an Angular binding failure.

The local ingest path now writes 1,000-row SQLite batches and returns HTTP 409
when another ingestion is already active. This prevents the previous
row-by-row multi-minute run from being retriggered into a database lock. The
same idempotent re-ingestion benchmark dropped from roughly 16 minutes to
about 3.5 seconds. The current verification is 517 backend tests, 4 frontend
tests, a successful Angular production build, and API liveness/readiness 200.

Commit `00123f2` is the verified demo baseline. Local branch
`codex/enhancement` points to it for future multi-agent/advanced-AI work;
`Merge-ResearchCopilot` remains the checked-out demo branch and `main` remains
unchanged. The supported API/frontend contract uses port 8001:
`run_local_api.ps1` starts Uvicorn on `127.0.0.1:8001` and Angular proxies
relative `/api` requests to that port.
