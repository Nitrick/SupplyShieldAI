# SupplyShieldAI — End-user flow and live-data roadmap

Status: `ACTIVE PRODUCT IMPROVEMENT BACKLOG`

Date opened: 27 November 2026

## Why this backlog exists

The application now has API-backed workbenches for intelligence, quality,
risk, evidence, recovery, and governed agent runs. The remaining product gap
is not another isolated screen: an operator must understand where they are in
the decision flow, whether the data is live and complete, and what to do next.

This document is the working checklist for closing that gap without moving
business decisions into the browser or presenting a valid zero-result as a
system failure.

## Current product flow: two separate tracks

```text
EXTERNAL SIGNAL / OPERATIONS TRACK
Configured GDELT dataset
  → Global Intelligence: browse stored events, articles, and relevance results
  → GDELT import/classification/relevance, article fetch/context analysis,
     and incident extraction (backend APIs only)
  → Extracted Incident Register
  → Risk Management: correlate saved incidents with operational records

SUPPLIER POLICY / RECOVERY TRACK
Knowledge & Documents: upload → chunk → index → inspect
  → Supplier Intelligence: check source registration/index consistency
  → Recovery Planning: compare supplier policy evidence with a scenario
  → Agentic Control Centre: repeat that deterministic evaluation, save a trace,
     and record a human approval/rejection

OPERATIONAL FOUNDATION
Operational Supply Chain: local sample entities, inventory, orders, shipments,
and freshness metadata used by current incident correlation
```

These are separate tracks today. Risk Management does not consume supplier
document RAG, Recovery Planning does not consume incident assessments, and the
Agentic workflow is not yet a business-case orchestrator. Its free-text goal is
stored for trace context; structured scenario fields drive the deterministic
recovery evaluator. The current page has no controls for GDELT import,
classification, relevance assessment, article fetch/context analysis, or
incident extraction, even though backend endpoints exist.
Content Quality is a separate workbench for persisted article-text quality;
it does not classify event relevance or assess operational risk.

The intended Step 4 product flow is to connect a validated incident to
operational impact, evidence-backed mitigation and recovery options, and a
governed review record. The rules and mappings for that connection are not yet
approved or implemented, so the UI must not imply that this end-to-end decision
flow already exists.

## Implemented in this improvement pass

| Area | Change | Benefit |
| --- | --- | --- |
| Shared operator orientation | Added one reusable status surface to all eight primary modules. | Every page now states its purpose, live state, last refresh, and recommended next action. |
| Dashboard | Added control-tower state derived from the four live summary sources. | Partial API failures, active risks, external signals, and healthy zero-risk state are distinguishable. |
| Knowledge & Documents | Added live register state and lifecycle-oriented status copy. | Operators can see whether the knowledge base is empty, pending indexing, or retrieval-ready before inspecting records. |
| Global Intelligence | Added active-stream state and refresh timestamp. Bound the incident list and detail/evidence APIs, added an inspect drawer, and ignored stale list responses after a tab/filter change. | A blank table is explained as no matches, loading, API failure, or a genuinely empty extracted-incident register; records can be inspected before risk correlation. |
| Content Quality | Added persisted-assessment state and review attention state. | Quality is clearly positioned as extraction integrity, separate from relevance and risk. |
| Risk Management | Added assessment-register state and execution state. | Operators can distinguish no saved assessments, a running assessment, review-required records, and an API outage. |
| Supplier Intelligence | Added evidence-readiness state. | Recovery readiness is tied to indexed, consistent sources rather than document count alone. |
| Recovery Planning | Added scenario/evaluation state. | The user sees whether the scenario is ready, being evaluated, blocked, or has evidence-coverage warnings. |
| Agentic Control Centre | Added governance state and refresh timestamp. | Pending human review is treated as the primary action, while guardrails remain visible. |
| Cross-page handoff | Added a Recovery Planning → Agentic scenario handoff, and an incident register → Risk Management link. | Scenario values carry forward and the operator can open the next actual stage without pretending it is already a unified case. |

## Flow corrections in progress

| Area | Current boundary | User-facing correction |
| --- | --- | --- |
| Global Intelligence incidents | The incident list and detail APIs exist, but the page previously ignored the list response and rendered a hard-coded empty state. The UI does not trigger GDELT import, classification, relevance, article fetch/context, or incident extraction. | Bind actual incidents and source evidence into the register/drawer; state which processing stages have no UI controls when the register is empty; link the operator to Risk Management. |
| Risk Management | Correlates extracted incidents to operational entities and stores evidence/status. Exposure/severity scoring is explicitly deferred; RAG is not part of this service. | Explain that scope and link to the actual source modules. |
| Recovery Planning | Deterministically compares indexed supplier document facts with an operator-entered scenario. It is not incident-risk assessment. | Name the supplier-document input and offer an explicit scenario handoff to the governed trace page. |
| Agentic Control Centre | Reuses the Recovery Planning evaluator, stores the run trace/recommendations, and pauses for a human decision. It does not use the risk assessment or execute actions. | Explain the audit/approval value, carry over scenario fields, and state the current AI/operations boundary. |

## Live-data contract

Every primary page should maintain these states:

1. `Loading` — the request is still in flight; do not render an empty-state
   conclusion.
2. `Ready` — the request succeeded; zero is a valid domain value.
3. `Attention` — data loaded but asks for review, indexing, or a broader
   query.
4. `Unavailable` — the request failed; show retry and preserve the reason.
5. `Freshness` — show the last successful read or explicitly say `Live API
   state` before the first successful read.

The shared operator brief introduced in this pass is the visible contract.
Backend response metadata already provides request IDs and response timing;
the next observability pass should expose that information only where it
helps an operator diagnose a slow or failed action.

The 27 November 2026 read-only API check found the current warm-path baseline:

| Endpoint | HTTP | Approx. server time | Interpretation |
| --- | ---: | ---: | --- |
| `/api/health` | 200 | 1 ms | Healthy |
| `/api/health/ready` | 200 | 1 ms | Ready |
| `/api/dashboard/summary` | 200 | 1 ms | Fast |
| `/api/documents` | 200 | 1 ms | Fast |
| `/api/gdelt/summary` | 200 | 512 ms | Main optimization candidate |
| `/api/gdelt/events?limit=10&offset=0` | 200 | 92 ms | Acceptable, monitor under larger pages |
| `/api/gdelt/articles/quality?limit=10&offset=0` | 200 | 2 ms | Fast |
| `/api/incident-risks/assessments` | 200 | 1 ms | Fast |
| `/api/agentic/runs` | 200 | 7 ms | Fast |

The GDELT summary should be profiled and optimized directly before introducing
client-side caching. The UI now exposes refresh state so the user can see the
request rather than wondering whether the page is frozen.

## Prioritised remaining work

### P0 — Make the product feel like one guided system

- [ ] Add remaining explicit route handoff actions where the next step is
  known, including Dashboard → Risk Management, Documents → Supplier
  Intelligence, and Supplier Intelligence → Recovery Planning. Incident
  Register → Risk Management and Recovery Planning → Agentic are implemented.
- [ ] Add UI controls for the existing GDELT ingest/classification/relevance/
  fetch/context/extraction stages, with per-stage progress/results and clear
  source/freshness labels.
- [ ] Add a shared action-result notification service so all pages use one
  accessible toast pattern, rather than each page owning a different notice
  implementation.
- [ ] Add request cancellation or stale-response guards to every list and
  detail request so a slower earlier request cannot overwrite a newer filter
  result.
- [ ] Add a common empty-state vocabulary: `No data yet`, `No matches`,
  `Unavailable`, and `Not indexed` must not look alike.
- [ ] Add a compact “data source / last updated” line to tables and drawers
  where a decision depends on freshness.

### P1 — Make live data more effective and easier to trust

- [ ] Add a backend/API health indicator to the shell or dashboard, backed by
  `/health` and `/ready` rather than a decorative development label.
- [ ] Add request duration and request ID to a collapsible diagnostics area on
  error states; keep the normal operator surface uncluttered.
- [ ] Add server-side pagination/limits and visible result counts to every
  high-volume list. Global Intelligence already has the pattern; apply it to
  any remaining large result surfaces.
- [ ] Debounce or cancel repeated GDELT filter requests and cache only stable
  summary reads with explicit invalidation after a refresh.
- [ ] Add route-level tests for initial load, refresh, empty response, API
  error, and detail drawer loading. The current frontend suite covers only
  the shell smoke tests.
- [ ] Add accessibility checks for focus return, Escape-to-close, live-region
  announcements, table headers, and keyboard-only navigation.

### P2 — Product depth and deployment readiness

- [ ] Add authenticated environment configuration instead of fixed local API
  URLs.
- [ ] Add role-aware visibility for assessment execution, evidence mutation,
  and Agentic approval.
- [ ] Add audit export for source lifecycle actions, assessment runs, and
  human decisions.
- [ ] Add real-time or polling refresh only where the underlying data changes
  asynchronously; do not refresh every page indiscriminately.
- [ ] Expand Agentic capabilities only after the deterministic workflow,
  evidence references, and approval boundary remain observable end-to-end.
- [ ] Run browser-level responsive, visual, and accessibility QA against the
  actual deployment build before release.

## Acceptance criteria for the next milestone

- A first-time operator can enter from Dashboard and identify the next safe
  action without reading project documentation.
- A user can tell apart stored external signals, incident-to-operations
  correlation, supplier-policy RAG evaluation, and the governed Agentic trace.
- No UI implies that exposure/severity scores, mitigation, routing, or a
  connected risk-to-recovery case exist before Step 4 implements them.
- Every API-backed page distinguishes loading, success-with-zero, attention,
  and failure states on first render.
- Every mutation or long-running action gives immediate progress feedback and
  a durable completion/error result.
- Every detail drawer opens with a contextual title, shows an in-drawer
  loading state, and never requires a second click or unrelated input event to
  bind data.
- A slow or failed API request can be correlated with a request ID in backend
  logs without exposing internals to ordinary users.
- No page presents a white control, white table header, or light modal surface
  against the dark enterprise shell.

## Change log

### 2026-11-28 — Actual risk, RAG, and Agentic boundaries clarified

- Corrected the roadmap from one misleading linear chain into the two current
  tracks: external incidents/operations and supplier-policy RAG/recovery.
- Recorded the missing GDELT import/classification/relevance/article-processing
  controls and the not-yet-built
  business-case bridge as product gaps, rather than implying the pages already
  share a risk case.
- Added incident list/detail binding and the Recovery Planning → Agentic
  scenario handoff through Angular navigation state to the current
  implementation scope. Scenario values do not appear in the URL.
- Angular production build passed with existing component style-budget
  warnings. Manual review with populated and empty incident data remains
  outstanding; frontend tests were not run in this pass.

## Verification baseline

- Angular production build: passed after the shared operator-status pass.
- Frontend tests: 4 passed after adding two shared operator-brief contract
  tests; route-level interaction coverage is still pending.
- Backend full suite from the previous lifecycle correction: `490 passed`.
- Live document reconciliation from the previous correction: `INDEXED`,
  `CONSISTENT`, 100 SQLite chunks, 100 vector chunks, zero missing and zero
  orphan vectors.

## Decision boundary

This backlog improves orientation, observability, and workflow clarity. It
does not authorize autonomous external actions, silent data mutation, a new
authentication model, or deployment. Those require explicit product and
environment decisions.
