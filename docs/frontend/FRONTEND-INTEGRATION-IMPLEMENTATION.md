# Angular Frontend Integration — Initial Evidence and Agentic Surface

Status: VERIFIED (initial integration scope)

## Objective and benefit

Replace the RAG/recovery placeholder pages with useful operator workflows and
connect the first Agentic capability to the stable backend contract. This makes
the implementation inspectable by a user while keeping deterministic business
rules and the human approval boundary in the backend.

## Requirements

- Use the existing FastAPI contracts rather than reimplementing backend rules.
- Show document lifecycle and index status clearly.
- Make evidence search results traceable to filename, chunk, and page where
  available.
- Show recovery outcomes, constraints, confirmations, and missing information.
- Make Agentic run status, ordered steps, recommendations, and approval state
  visible.
- Require a human comment before approving or rejecting an Agentic run.
- Keep the build self-contained so offline build verification does not depend
  on downloading a Google Font.
- Update stale scaffold tests and requirements when the routed application
  replaces the generated starter content.

## Scope and exclusions

In scope: Angular services/models for documents, recovery, and Agentic runs;
Documents, Supplier Intelligence, Recovery Planning, and Agentic Control Centre
pages; routing/sidebar navigation; responsive styles; build/test verification.

Out of scope: browser-side feasibility decisions, autonomous actions, a new
authentication flow, real-time streaming, and new backend endpoints beyond
the already verified contracts.

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Added typed document and recovery API clients. | `frontend/src/app/core/models/document.models.ts`, `frontend/src/app/core/services/documents.ts`, `frontend/src/app/core/services/recovery.ts` | Keeps API boundaries explicit and gives the pages one reusable integration layer. | Angular build passed. |
| 2026-11-26 | Replaced Documents placeholder with upload, search, chunk/index, and reconciliation controls. | `frontend/src/app/features/documents/` | Makes RAG lifecycle and provenance inspectable by operators. | Angular build passed. |
| 2026-11-26 | Replaced Supplier Intelligence placeholder with source readiness and index-health view. | `frontend/src/app/features/supplier-intelligence/` | Shows which sources can participate in current evidence evaluation. | Angular build passed. |
| 2026-11-26 | Replaced Recovery Planning placeholder with deterministic evaluation form and evidence-aware result cards. | `frontend/src/app/features/recovery-planning/` | Connects the approved recovery evaluator to an operator workflow without moving policy logic into the browser. | Angular build passed. |
| 2026-11-26 | Added Agentic Control Centre route/sidebar integration and approval controls. | `frontend/src/app/features/agentic-control-centre/`, `frontend/src/app/app.routes.ts`, `frontend/src/app/layout/sidebar/sidebar.html` | Provides a controlled UI for the trace/approval API. | Angular build and frontend tests passed. |
| 2026-11-26 | Removed external font download from the global stylesheet and updated the generated title assertion to match the routed shell. | `frontend/src/styles.scss`, `frontend/src/app/app.spec.ts` | Makes verification reproducible offline and removes a stale starter requirement. | `npm test -- --watch=false`: 2 passed. |
| 2026-11-26 | Replaced corrupted dashboard glyphs and misleading pipeline states with inline SVG icons and data-aware status labels; corrected the same encoding issue in Risk Management. | `frontend/src/app/features/dashboard/dashboard.html`, `dashboard.scss`, `dashboard.ts`, `frontend/src/app/features/risk-management/risk-management.html` | Restores visual clarity and distinguishes unavailable data from a valid zero-result state. | `npm run build` passed; frontend tests: 2 passed; API smoke checks returned 200 for dashboard, risks, GDELT summary, incidents, and events. |
| 2026-11-26 | Introduced the approved dark enterprise design system, persisted collapsible navigation, route-derived breadcrumbs, grouped navigation, and responsive shell behavior. | `frontend/src/styles.scss`, `frontend/src/app/layout/`, sidebar/header/main-layout files | Creates one consistent application shell for analytics, intelligence, evidence, recovery, and governance modules. | Angular build and frontend tests passed. |
| 2026-11-26 | Added a current-page geographic coverage summary and purpose explanation to Global Intelligence. | `frontend/src/app/features/intelligence/intelligence.ts`, `intelligence.html`, `intelligence.scss` | Shows only actual country/coordinate data returned by GDELT and clarifies that signals are not confirmed risks. | Angular build and frontend tests passed. |
| 2026-11-26 | Standardized the dark component contract across Content Quality, Risk Management, Documents, Supplier Intelligence, and Recovery Planning. | `frontend/src/styles.scss` | Removes route-specific light controls, table headers/rows, status badges, metric cards, drawers, modals, notices, and native file-picker styling. Establishes one reusable surface, control, status, and overlay treatment. | `npm run build` passed; `npm test -- --watch=false`: 2 passed. |
| 2026-11-27 | Corrected the remaining table-header inconsistency between Global Intelligence and Content Quality. | `frontend/src/styles.scss` | Content Quality’s component-level `<th>` rule was still painting a light strip while Global Intelligence styled the `<thead>`. The final table contract now styles both the header row and individual cells with the same dark surface, typography, height, padding, borders, and hover behavior. | Frontend build and tests run after patch. |
| 2026-11-27 | Repaired the Knowledge & Documents reconciliation contract and added lifecycle feedback. | `frontend/src/app/features/documents/`, `frontend/src/app/features/supplier-intelligence/`, `frontend/src/app/core/models/document.models.ts`, `backend/app/services/rag/reconciliation_service.py` | The API returned `missing_vector_ids` and `orphan_vector_ids`, while the UI read different property names; the API also omitted the filename. This caused the inspect drawer to fail while rendering its report. The page now loads the selected filename, shows the correct counts and IDs, explains SQLite versus ChromaDB, shows initial register loading, and displays fading progress/success/error toasts for Upload, Chunk, Index, Inspect, and Search. | Backend reconciliation tests: 3 passed; frontend tests: 2 passed; `npm run build` passed. Live reconciliation returned `INDEXED`, `CONSISTENT`, 100 SQLite chunks, 100 vector chunks, 0 missing, 0 orphan. |
| 2026-11-27 | Fixed async data binding across non-signal pages and detail drawers. | `frontend/src/app/features/documents/documents.ts`, `supplier-intelligence.ts`, `recovery-planning.ts`, `agentic-control-centre.ts` | The Angular app has no `zone.js`; ordinary fields changed inside HTTP subscriptions were not scheduling a view refresh, so data appeared only after the next click, typing, or tab event. Added `ChangeDetectorRef.markForCheck()` after async success/error and delayed-toast updates so initial loads, modal contents, action states, and API errors render immediately. | `npm test -- --watch=false`: 2 passed; `npm run build` passed. |

| 2026-11-27 | Added shared operator orientation and live-state summaries across the primary modules. | `frontend/src/app/shared/operator-brief/`, all eight primary feature templates and controllers | Gives every page one consistent answer to purpose, current data state, freshness, and next safe action. This closes the product-flow gap between functional workbenches and a guided end-user experience. | `npm run build` passed; component-style budget warnings remain. |
| 2026-11-29 | Added live GDELT sync/status, incident impact-assessment display, and persisted incident-risk context across the handoff pages. | `frontend/src/app/features/intelligence/`, `risk-management/`, `recovery-planning/`, `agentic-control-centre/`, typed intelligence/Agentic models and services | The operator can tell whether the current intelligence is a fresh auditable snapshot, why an extracted incident passed content/impact validation, why an operational asset is linked, and what context is carried into recovery/approval. | 505 backend tests; 4 frontend tests; Angular production build passed with existing style-budget warnings; populated browser review pending. |
| 2026-11-29 | Repaired the post-merge workflow files and integrated Research Copilot with saved provider configuration. | `frontend/src/app/features/research-copilot/`, `frontend/src/app/core/services/research-copilot.ts`, restored Intelligence/Risk/Recovery/Agentic feature files | Keeps the new co-pilot while preserving the complete connected workflow; loads provider/model settings from the protected backend and never persists a personal API key in browser storage. | 6 focused co-pilot tests; 511 backend tests; 4 frontend tests; production build passed; provider/network and populated-browser checks remain manual. |
| 2026-11-29 | Repaired the visual and type-contract regressions exposed by the ResearchCopilot merge. | `frontend/src/app/features/intelligence/intelligence.scss`, `agentic-control-centre.scss`, Risk/Recovery/Operations templates and styles, `frontend/src/app/core/models/operational.models.ts`, `frontend/angular.json`, `backend/app/services/recovery/recovery_service.py` | Restores the main-branch pipeline flex layout, evidence/decision surfaces, risk and recovery handoffs, and five-column operational metrics; widens the Agentic trace drawer for its evidence payload; aligns shipment fields with the restored template; and keeps the legacy recovery simulator lazy during router import. | `npm run build` passed; `npm test -- --watch=false`: 4 passed; backend suite: 511 passed. Port-8001 browser smoke remains a manual check because an existing local process occupied that port during verification. |
| 2026-11-29 | Replaced inline GDELT operation output with a consistent result drawer and collapsed Agentic supplier decisions by default. | `frontend/src/app/features/intelligence/intelligence.ts`, `intelligence.html`, `intelligence.scss`, `frontend/src/app/features/agentic-control-centre/agentic-control-centre.html`, `agentic-control-centre.scss`, `frontend/angular.json` | The pipeline now explains what each completed stage changed, shows scalar counters first, keeps raw JSON behind a technical disclosure, keeps the latest persisted live snapshot available from the status bar without opening it on every Intelligence load, and lets the user close or reopen the detail drawer. Supplier and delivery-mode results no longer expand the whole page; each supplier and standard/expedited mode is opened intentionally with the same dark disclosure treatment. | `npm run build` passed; populated-browser interaction remains a manual gate. |
| 2026-11-29 | Added the combined decision-case surface to Agentic and removed stale Recovery Planning copy that described Risk Management as disconnected. | `frontend/src/app/features/agentic-control-centre/`, `frontend/src/app/features/recovery-planning/recovery-planning.html`, `frontend/src/app/features/risk-management/` | A trace now distinguishes GDELT incident evidence, operational assessment evidence, and supplier-policy evidence; approval is only offered when the persisted case is ready, while zero incidents remains an honest empty state. | `npm run build` passed; 4 frontend tests; populated three-source manual review pending. |

## Acceptance criteria

- [x] Angular production build completes without network font retrieval.
- [x] Frontend unit test suite passes.
- [x] RAG document lifecycle actions are reachable from the UI.
- [x] Recovery results preserve outcome, explanation, conditions, and missing
  information from the backend.
- [x] Agentic runs remain approval-gated and no external action is exposed.
- [x] Routes and sidebar entries are present for the implemented surfaces.
- [x] Dashboard icons render as stable SVGs and zero-result states are not
  presented as system errors or unfinished processing.
- [x] Shared shell uses the approved dark tokens, grouped navigation,
  persistent collapse preference, and responsive layout.
- [x] Global Intelligence explains its purpose and visualizes only actual
  geographic coverage available in the loaded event data.
- [x] Shared buttons, fields, tables, status badges, metric cards, drawers,
  modals, notices, and file controls use the same dark enterprise treatment
  across all implemented routes.

## Limitations and next steps

- API URLs are currently local development URLs (`127.0.0.1:8001`); deployment
  configuration should provide an environment-specific base URL.
- Browser-level visual/manual QA and authentication integration remain future
  work.
- End-user workflow handoffs, shared notifications, stale-response guards,
  API health visibility, and route-level interaction tests are tracked in
  `docs/frontend/FRONTEND-END-USER-FLOW-AND-LIVE-DATA-ROADMAP.md`.
- Broader Agentic capabilities remain intentionally separate from this initial
  control surface.
- A full geometry-based world map is intentionally deferred until a verified
  map/geometry source and product interaction requirement are approved.
