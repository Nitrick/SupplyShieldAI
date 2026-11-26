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

- API URLs are currently local development URLs (`127.0.0.1:8000`); deployment
  configuration should provide an environment-specific base URL.
- Browser-level visual/manual QA and authentication integration remain future
  work.
- Broader Agentic capabilities remain intentionally separate from this initial
  control surface.
- A full geometry-based world map is intentionally deferred until a verified
  map/geometry source and product interaction requirement are approved.
