# SupplyShieldAI Requirements Register

Last reviewed: 2026-11-29

This register is the source of truth for milestone requirements. A requirement
is not considered complete because code exists; it needs implementation and
repeatable verification evidence. Proposed requirements are intentionally
separate from approved business rules.

## Approved business rules

| ID | Requirement | Status | Evidence / owner record |
| --- | --- | --- | --- |
| BR-001 | Below-MOQ results are `CONDITIONAL`, not automatically infeasible. | VERIFIED | RAG 9.4 record; recovery evaluation tests |
| BR-002 | Unspecified expedited availability is `CONDITIONAL`. | VERIFIED | RAG 9.4 record; recovery evaluation tests |
| BR-003 | Standard and expedited delivery are evaluated independently. | VERIFIED | RAG 9.4 record; recovery evaluation tests |
| BR-004 | Feasibility is determined by deterministic business rules; an LLM may explain but never decide it. | VERIFIED | RAG 9.4 and 9.6 records |
| BR-005 | Supplier facts remain separate from interpretation and explanation. | VERIFIED | RAG 9.3 and 9.6 records |
| BR-006 | Only `INDEXED` documents count as current RAG evidence. | VERIFIED | RAG 9.5 record; retrieval tests |
| BR-007 | Missing inventory, capacity, willingness, dispatch dates, or guarantees are never inferred. | VERIFIED | RAG 9.3/9.4 records |
| BR-008 | Supplier-dependent conditions require human review and supplier confirmation. | VERIFIED | RAG 9.4/9.6 records |
| BR-009 | Existing recovery APIs, Human Review rules, GDELT pipeline, and synthetic simulator remain compatible. | VERIFIED | RAG 9.7 regression record |

## RAG 9.2.8 acceptance baseline

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| R92-001 | Parent document ID is a non-empty string. | VERIFIED | `EvidenceService._validate_document_chunks`; focused tests |
| R92-002 | Chunks are a list of dictionaries with valid IDs, parent identity, filename, string content, and valid optional page number. | VERIFIED | `EvidenceService._validate_document_chunks`; focused tests |
| R92-003 | Any malformed chunk makes the whole document unreadable; no partial extraction occurs. | VERIFIED | Focused evidence service tests |
| R92-004 | Empty-chunk documents are counted separately from unreadable documents. | VERIFIED | Focused evidence service tests |
| R92-005 | Invalid supplier evidence is isolated while other valid supplier documents are preserved. | VERIFIED | Focused evidence service and API tests |
| R92-006 | Coverage categories and IDs remain mutually exclusive and internally consistent. | VERIFIED | `EvidenceCoverage` validators and focused model tests |
| R92-007 | Duplicate model declarations do not create Pydantic class identity mismatches. | VERIFIED | RAG 9.2.8 correction; 487-test regression run |

## RAG 9.3–9.7 requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| R93-001 | Harden extraction and validation without changing approved business rules. | VERIFIED | [RAG 9.3 record](RAG-9.3-EVIDENCE-EXTRACTION-AND-VALIDATION.md); 494 full-tree tests passed |
| R93-002 | Preserve provenance integrity for every extracted fact. | VERIFIED | RAG 9.3 record; evidence/model and full-tree tests |
| R94-001 | Evaluate recovery deterministically with independent delivery modes and explicit outcome precedence. | VERIFIED | RAG 9.4 record; 16 recovery evaluation tests passed |
| R95-001 | Use existing indexed-document lifecycle and retrieval components without treating similarity as feasibility. | VERIFIED | RAG 9.5 record; 494 full-tree tests passed |
| R96-001 | Return evidence-backed explanations with consistent API contracts and traceable references. | VERIFIED | RAG 9.6 record; recovery/API tests |
| R97-001 | Verify unit, integration, regression, and real-data behavior with reproducible evidence. | VERIFIED | RAG 9.7 record; 494 tests and real SQLite evidence run |

## RAG 9.8–10.0 requirements and deferred extensions

The operational/end-to-end slice below was approved and verified. Deferred
extensions remain separate because they require a deployment target or an
additional failure-policy decision.

| ID | Proposed requirement | Status | Evidence |
| --- | --- | --- |
| R98-001 | Add the approved production-readiness slice: structured observability, correlation IDs, safe readiness checks, and compatibility diagnostics. | VERIFIED | RAG 9.8 record; health/lazy-initialization tests |
| R99-001 | Add the approved integration/reliability slice: read-only vector drift reconciliation and preserved idempotent re-index behavior. | VERIFIED | RAG 9.9 record; reconciliation tests |
| R100-001 | Perform final RAG end-to-end validation and publish an implementation evidence package before Agentic AI. | VERIFIED | RAG 10.0 record; 505 backend tests; end-to-end contract test |
| R98-002 | Add deployment-specific metrics, secret-management, and environment policy controls. | DEFERRED | Requires deployment target and environment approval |
| R99-002 | Add automatic vector repair and external-service retry orchestration. | DEFERRED | Requires operational failure policy approval |

## Agentic AI requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| AG-001 | Agentic workflows must reuse deterministic recovery evaluation as the feasibility authority. | VERIFIED | Agentic workflow service and API tests |
| AG-002 | Agent runs must persist ordered steps, source references, recommendations, and approval decisions. | VERIFIED | SQLite trace repository; Agentic tests |
| AG-003 | Agentic runs must stop at human approval and never execute autonomous supplier/recovery actions. | VERIFIED | `WAITING_FOR_APPROVAL` contract and reject/approve tests |
| AG-004 | Frontend agent controls must be built only after the API contract is stable. | VERIFIED | Agentic Control Centre; Angular build and tests |
| AG-005 | A production Agentic run must join persisted GDELT incident context, the incident-to-operations assessment, and indexed supplier-policy evidence; approval must be blocked when the combined case is not ready. | IN VERIFICATION | `AgenticDecisionCaseService`, combined trace panel, approval guard, and focused decision-case tests; populated browser flow pending |

## Frontend integration requirements

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| FE-001 | Replace RAG/recovery placeholder pages with API-backed document, supplier-evidence, and recovery-planning workflows. | VERIFIED | Frontend integration record; Angular build |
| FE-002 | Expose Agentic run trace and approval controls without bypassing backend human approval. | VERIFIED | Frontend integration and Agentic records; Angular build/tests |
| FE-003 | Keep frontend verification reproducible offline and keep generated scaffold requirements current. | VERIFIED | Local font fallback; updated `app.spec.ts`; frontend tests |
| FE-004 | Use stable icon markup and data-aware status labels so encoding errors and valid zero-result states are not shown as broken UI. | VERIFIED | Frontend integration record; dashboard build/API smoke checks |
| FE-005 | Use one dark enterprise shell with grouped navigation, collapsible sidebar, route-derived context, and responsive behavior across modules. | VERIFIED | Frontend integration record; Angular build/tests |
| FE-006 | Show Global Intelligence geographic coverage only from actual returned event data and clearly distinguish signals from confirmed risk. | VERIFIED | Frontend integration record; typed GDELT event model and build/tests |
| FE-007 | Keep shared controls, fields, tables, statuses, metric cards, notices, drawers, modals, and file controls visually consistent with the approved dark enterprise theme across every implemented route. | VERIFIED | Frontend integration record; shared style contract; Angular build/tests |
| FE-008 | Bind the persisted GDELT incident list and incident detail/evidence response in Global Intelligence; do not present a hard-coded empty state. | IN VERIFICATION | Typed list/detail API bindings and drawer implemented; Angular production build passed; manual populated/empty-state review pending |
| FE-009 | Preserve the main-branch dark layout and typed data contracts when the ResearchCopilot branch is merged, including right-aligned pipeline actions, parallel operational metrics, readable evidence drawers, and complete risk/recovery handoffs. | VERIFIED | Restored main-branch workflow styles/templates, operational shipment model fields, and Agentic drawer sizing; 511 backend tests, 4 frontend tests, and production build passed |

## Cross-module workflow requirements

| ID | Requirement | Status | Evidence / owner record |
| --- | --- | --- | --- |
| FLOW-001 | Explain the current boundary between incident-to-operations correlation, supplier-policy RAG recovery evaluation, and the Agentic audit/approval wrapper. | IN VERIFICATION | Updated risk, recovery, and Agentic UI copy; manual user review pending |
| FLOW-002 | Expose the existing GDELT ingest, classification, relevance, article-fetch/context-analysis, and incident-extraction stages in Global Intelligence with progress and results. | IN VERIFICATION | Pipeline workbench actions, stage counts, notices, and last-operation results implemented; populated/empty-state review pending |
| FLOW-003 | Connect a validated incident and its operational impact to supplier evidence, recovery options, and a governed review case using approved rules. | IN VERIFICATION | Agentic now resolves persisted GDELT incident + operational assessment and merges supplier RAG coverage into `decision_case`; approved scoring/routing mappings remain open |
| FLOW-004 | Make the GDELT event -> article -> relevance/context -> incident path visible and attributable to its source record, status, and latest operation. | IN VERIFICATION | Global Intelligence pipeline workbench and typed GDELT service actions; frontend build and manual review pending |
| FLOW-005 | Carry validated incident/risk context into recovery and Agentic review without inventing recovery quantities, dates, or feasibility values. | IN VERIFICATION | Router-state handoff plus backend resolution/persistence of Agentic `decision_context`; end-to-end populated manual trace pending |
| FLOW-006 | Show RAG evidence coverage and supplier decision reasoning at document, chunk, field, value, and missing-confirmation level. | IN VERIFICATION | Agentic evidence coverage and supplier-decision detail UI; focused workflow verification pending |
| FLOW-007 | Show operational route, transport mode, planned/actual dates, transit time, schedule variance, and route-data gaps for shipment decisions. | IN VERIFICATION | Operational API enrichment, typed frontend model, and shipment table; sample-data acceptance pending |
| FLOW-008 | Map every workflow API to a user-visible purpose or explicitly document it as an internal orchestration boundary. | IN PROGRESS | GDELT pipeline methods and API guide expanded; remaining route-to-screen audit is open |
| FLOW-009 | Preserve and show the content-quality and supply-chain-impact decision that allowed an extracted article to become an incident. | VERIFIED | Incident detail projection from persisted extraction-run impact assessments; repository/UI tests and Angular build |
| FLOW-010 | Explain exactly why a persisted incident is linked to a supplier, product, location, or shipment. | IN VERIFICATION | Persisted match rule/attributes/evidence and Risk detail drawer; populated manual review remains |

## Open-source/local-first production closure requirements

These requirements are the active next phase after the verified RAG 9.3–10.0
and initial Agentic slices. They are intentionally staged so a login screen is
not mistaken for complete production authorization.

| ID | Requirement | Status | Evidence / owner record |
| --- | --- | --- | --- |
| AUTH-001 | Reuse the backend Argon2id/JWT/SQLite identity contract with the approved `ADMIN`, `ANALYST`, and `DOMAIN_EXPERT` roles. | VERIFIED | Existing auth service, repository, dependency, and auth test records |
| AUTH-002 | Provide a dark, local-first frontend login, session-only token storage, bearer interceptor, `401` session clearing, guarded shell routes, and logout. | VERIFIED | [Step 1A identity record](../production/STEP-1-IDENTITY-FOUNDATION.md); user manual validation reported complete |
| AUTH-003 | Keep Agentic approval controls role-aware: `ADMIN` and `DOMAIN_EXPERT` may review/decide; `ANALYST` may inspect. | VERIFIED | Step 1A identity record; frontend build/tests and user manual role check |
| AUTH-004 | Enforce authentication and role authorization on direct business API routes, not only in the browser. | VERIFIED | [Step 1B API authorization record](../production/STEP-1B-API-AUTHORIZATION-AND-ADMIN-LIFECYCLE.md); 25 focused authorization tests and 505 backend tests passed; user manual test reported complete |
| AUTH-005 | Add minimal administrator user lifecycle and auditable role/activation changes. | VERIFIED | Step 1B API authorization record; focused authorization tests; user manual test reported complete |
| PROD-001 | Keep local development and future deployment configuration explicit for JWT secrets, CORS, persistent storage, and readiness checks. | PLANNED | Production closure backlog; deployment target still approval-gated |
| DATA-001 | Define a validated operational supply-chain model for suppliers, products/materials, locations, inventory, orders, shipments, and freshness metadata. | IN VERIFICATION | [Step 2 operational model record](../production/STEP-2-OPERATIONAL-SUPPLY-CHAIN-MODEL.md); 6 focused tests and 505-test regression |
| LIVE-001 | Ingest approved open/free external sources through repeatable adapters with provenance, freshness, validation, and failure state. | IN VERIFICATION | Bounded GDELT 2.0 live-export adapter, 61-column normalization, manifest checksum, provenance table, failure state, API/UI controls, and live-ingestion tests |
| LIVE-002 | Keep live-source ingestion bounded and auditable: no background crawler, no article execution during event ingest, safe archive limits, and provider attribution. | VERIFIED | `GdeltLiveIngestionService`; safety/provenance tests; GDELT manifest and export metadata stored per run |
| DEC-001 | Produce explainable business outputs for exposure, impact, mitigation, routing, and five/ten-day recovery scenarios from authoritative data. | IN PROGRESS — joined evidence case | Incident impact validation, incident-to-asset evidence, supplier-policy constraints, and combined Agentic trace are visible; approved exposure/severity/routing policy and post-approval plan remain open |
| AI-001 | Add advanced local AI assistance only after deterministic operational and decision layers are verified; AI must not replace business-rule authority. | DEFERRED | LangChain/LangGraph intentionally paused by user |
| AI-002 | Provide an authenticated, evidence-grounded Research Copilot that can cite indexed supplier documents and optional GDELT public metadata while keeping provider credentials protected and deterministic decisions authoritative. | IMPLEMENTED — provider/manual verification pending | `docs/features/RESEARCH-COPILOT.md`; `/api/research/chat`; encrypted provider configuration routes; focused unit coverage |
| DEMO-001 | Prepare a reproducible IIT Roorkee demonstration on Streamlit using the existing business/API logic, no new paid service, clear sample/historical data labels, and the appropriate login boundary. | IN VERIFICATION | [Demo deployment assessment](../production/DEMO-DEPLOYMENT-OPTIONS.md); Streamlit target confirmed; UI/API integration and data hosting pending |

## Requirement change log

### 2026-11-29 — Live GDELT source and explainable cross-module evidence

- Added a bounded, operator-triggered GDELT 2.0 live-export sync. It reads the
  official manifest, verifies the archive MD5, accepts the live 61-column
  format, persists a local auditable snapshot, and records success/failure
  provenance without starting a background crawler.
- Added Global Intelligence controls and status for live sync. The visible
  sequence is now sync/ingest → classify → relevance → fetch/content quality
  → context → impact validation/incident extraction.
- Added persisted impact-assessment projection to incident detail so users can
  see the outcome, confidence, category, reason codes, evidence excerpts, and
  limitations that allowed or prevented incident persistence.
- Added persisted correlation detail to Risk Management and carried the
  matched asset, rule, strength, explanation, and evidence count into Recovery
  Planning and Agentic context. This is an investigation link, not a hidden
  severity score.
- Verification: 505 backend tests, 4 frontend tests, and Angular production
  build passed. Existing Intelligence and Agentic style-budget warnings remain.
- Still open: live operational/ERP data, approved exposure/severity/routing
  policy, complete recovery route/date recommendations, post-approval action
  plan, and manual populated-flow acceptance. The persisted combined
  decision-case handoff is recorded in the follow-up entry below.

### 2026-11-29 — Combined GDELT, operations, and supplier decision case

- Added an Agentic decision-case resolver that loads the persisted incident and
  operational assessment referenced by the Risk Management handoff.
- Added the resolved incident/assessment snapshots and supplier RAG coverage
  to the Agentic trace so a reviewer can inspect the three source groups in
  one drawer.
- Added an approval guard: an authorized reviewer may reject a waiting run,
  but approval is accepted only when the combined case is
  `READY_FOR_HUMAN_REVIEW`.
- Added focused tests for resolution, persistence, and the approval boundary.
- Verified: 515 backend tests, 4 frontend tests, and Angular production build;
  populated three-source manual verification remains open. The current local
  database still has zero persisted extracted incidents and assessments, so a
  direct Agentic run correctly reports `UNLINKED` until upstream stages create
  a case.

### 2026-11-26 — Documentation traceability added

- Added milestone-level records for RAG 9.3 through RAG 10.0.
- Recorded the RAG 9.2.8 acceptance baseline as verified.
- Kept RAG 9.8–10.0 explicitly approval-gated because they are proposed scope.
- Added a rule that requirement and milestone records must be updated in the
  same work session as implementation and verification.

### 2026-11-26 — RAG 9.3 provenance hardening started

- Added duplicate chunk-ID rejection and strict optional provenance metadata
  validation.
- Preserved the existing behavior that does not require unique chunk indexes;
  the current chunking fixtures use document-local metadata that may repeat.
- Evidence/model regression result: 56 passed.

### 2026-11-26 — RAG 9.4–9.7 verification started

- Marked the existing deterministic recovery evaluator verified against the
  approved rules; no second evaluator was created.
- Added the RAG 9.5 non-`INDEXED` evidence boundary check.
- Recorded the current RAG 9.6 response/API contract baseline.
- Started the RAG 9.7 full-regression and real-data evidence record.

### 2026-11-27 — Open-source production-closure steps advanced

- Marked direct business API authorization and the local administrator
  lifecycle verified after the user reported the manual security checks
  complete; the focused authorization suite passed 25 tests.
- Added the operational supply-chain model requirement as `DATA-001` and
  placed it in verification pending the user's manual Step 2 acceptance.
- Recorded the local sample boundary explicitly as `LOCAL_SAMPLE` and `STALE`;
  live external data remains the separate `LIVE-001` Step 3 requirement.
- Assessed no-budget IIT Roorkee demo deployment options and recorded the
  required configuration, persistence, and authentication work. The user
  confirmed Streamlit as the intended platform; Streamlit UI/API integration
  remains to be implemented.
- Recovery/evidence/API regression result: 85 passed.

### 2026-11-26 — Real-data expectation corrected

- Updated the RAG-9.2 worked example to reflect the current indexed policy
  text: Global Raw Materials has no stated delivery region, so expedited
  evaluation is `INSUFFICIENT_EVIDENCE`.
- Confirmed the implementation did not infer a region or supplier availability.

### 2026-11-26 — RAG 9.8–10.0 implementation started

- User approved proceeding through RAG 10.0 before Agentic AI.
- Scope remains operational and additive: observability, readiness,
  reconciliation, contract validation, and end-to-end evidence.
- No recovery business rule, Human Review rule, GDELT behavior, simulator
  behavior, or autonomous external action was changed.

### 2026-11-26 — RAG 9.8–10.0 verified

- Verified structured request observability, read-only readiness checks, vector
  drift reconciliation, and end-to-end recovery contract behavior.
- Final complete backend/root regression result: 502 passed, 3 dependency/cache
  warnings.
- Deferred deployment-specific metrics, automatic vector repair, and external
  retry orchestration rather than presenting them as implemented.

### 2026-11-26 — Agentic AI initial workflow

- Added the first controlled Agentic workflow after RAG 10.0.
- Persisted ordered execution traces and evidence references in a dedicated
  SQLite repository.
- Enforced `WAITING_FOR_APPROVAL` before `COMPLETED` or `CANCELLED`.
- Added additive Agentic API routes and verified run/trace/rejection behavior.
- No autonomous external action was added.

### 2026-11-26 — Angular frontend integration

- Replaced the Documents, Supplier Intelligence, and Recovery Planning
  placeholders with API-backed operator workflows.
- Added the Agentic Control Centre after the API contract stabilized; the UI
  displays traces and requires a human comment before approval or rejection.
- Removed the external font download dependency so production builds are
  reproducible offline.
- Updated the generated app test to assert the real routed shell.
- Frontend result: `npm run build` passed with existing component-style budget
  warnings; `npm test -- --watch=false` passed 2 tests.

### 2026-11-26 — Frontend visual/data-state correction

- Replaced mojibake dashboard glyphs with inline SVG icons for refresh,
  inventory, risk, intelligence, incident, pipeline, and source indicators.
- Corrected the same encoding issue in Risk Management.
- Changed hard-coded pipeline `Pending` labels to data-aware states such as
  `No records`, `No active risks`, and `Unavailable`.
- Confirmed dashboard, risks, GDELT summary, incident summary, and event APIs
  return HTTP 200 with current data.

### 2026-11-26 — Dark enterprise shell and intelligence context

- Applied the approved dark design tokens and shared them across the shell and
  established workbenches.
- Added desktop sidebar collapse with local persistence, mobile drawer
  compatibility, grouped navigation, accessible titles, and route-derived
  breadcrumbs.
- Added a Global Intelligence purpose panel and current-page geographic
  coverage summary based only on actual GDELT event country/coordinate fields.
- Deferred a full geometry-based map until a verified geometry source and
  interaction requirement are approved.

### 2026-11-26 — Cross-module dark component consistency

- Corrected the remaining route-level light-theme leakage identified during
  visual review: Content Quality filters/table rows/detail drawer, legacy
  Documents and Supplier Intelligence actions, Recovery Planning inputs and
  status states, and Risk Management execution surfaces.
- Added one shared component contract for buttons, fields, tables, status
  badges, notices, metric cards, drawers, modals, and native file controls.
- Recorded the change as FE-007 so future frontend requirements and reviews
  can verify consistency rather than treating each route as a separate theme.
- `npm run build` passed with existing component-style budget warnings;
  `npm test -- --watch=false` passed 2 tests.

### 2026-11-26 — RAG 9.3–9.7 verified

- Verified extraction hardening, deterministic evaluation, indexed-lifecycle
  filtering, evidence-backed API responses, and full regression behavior.
- Recovery/evidence/API set: 86 passed.
- Complete backend/root test trees: 494 passed.
- Real indexed-data validation: 3 documents scanned, 3 suppliers identified;
  standard outcomes were all `INFEASIBLE`, expedited outcomes were
  `CONDITIONAL`, `INSUFFICIENT_EVIDENCE`, and `CONDITIONAL` based on actual
  policy text.
- `compileall` was separately blocked by pre-existing `.pyc` permission
  errors and is not recorded as a product failure.

### 2026-11-29 — Research Copilot merge repair and provider contract

- Repaired the post-merge frontend regressions without removing the new
  Research Copilot route: the complete Global Intelligence, Risk Management,
  Recovery Planning, and Agentic workflow versions are restored.
- Added authenticated provider configuration resolution so a saved per-user
  provider/model is reused by chat, while one-request personal keys remain
  ephemeral.
- Added persistent Fernet-key startup configuration and actionable `503`
  responses for missing/invalid provider-encryption setup.
- Documented the supported workspace/OpenRouter/OpenAI/Anthropic providers,
  model defaults, GDELT metadata boundary, source citation contract, and
  manual verification sequence in the feature record and API guide.
- The co-pilot is an optional explanation/research layer. It does not replace
  deterministic risk/recovery rules and it does not execute external actions.

### 2026-11-29 — Post-merge visual and data-contract repair

- Restored the main-branch Global Intelligence, Agentic, Risk, Recovery, and
  Operational Supply Chain visual/workflow contracts that were overwritten by
  older merge versions.
- Added the missing operational shipment typings required by the restored
  route/mode/date/transit table and widened the Agentic trace drawer for
  evidence-heavy review.
- Made the legacy recovery simulator import lazy so the recovery router can be
  imported safely from the backend test/deployment entry point.
- Verification: 511 backend tests passed, 4 frontend tests passed, and the
  Angular production build passed. Browser-level populated-data validation is
  still required on the supported 8001 API process.

### 2026-11-29 — Result drawer and collapsed decision review

- Global Intelligence now presents completed pipeline actions and the live
  GDELT source snapshot through one consistent, closable detail drawer. The
  main workbench shows only a meaningful status summary; technical JSON is
  available on demand for maintenance and debugging.
- Agentic Control Centre supplier and delivery-mode decisions are collapsed by
  default and expand per supplier/mode, preserving evidence references,
  constraints, and follow-up requirements without overwhelming the trace.
- This is a presentation and reviewability improvement only: pipeline APIs,
  deterministic recovery rules, evidence values, and approval boundaries are
  unchanged.
- Verification: Angular production build passed without component-style budget
  warnings; populated browser review is still required.
