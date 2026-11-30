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

## Current end-user flow

```text
EXTERNAL SIGNAL / OPERATIONS TRACK
Live or stored GDELT snapshot
  → Global Intelligence: sync/browse events, articles, relevance, quality,
     context, impact validation, and incident results
  → GDELT classification/relevance, article fetch/context analysis,
     and incident extraction
  → Extracted Incident Register
  → Risk Management: correlate saved incidents with operational records

SUPPLIER POLICY / RECOVERY TRACK
Knowledge & Documents: upload → chunk → index → inspect
  → Supplier Intelligence: check source registration/index consistency
  → Recovery Planning: compare supplier policy evidence with a scenario
  → Agentic Control Centre: join the persisted GDELT incident and operational
     assessment with supplier evidence, repeat the deterministic evaluation,
     save a trace, and record a governed human approval/rejection

OPERATIONAL FOUNDATION
Operational Supply Chain: local sample entities, inventory, orders, shipments,
and freshness metadata used by current incident correlation
```

These remain distinct evidence tracks, but the handoff is now explicit. Risk
Management correlates a validated incident with operational entities and
persists the exact matching rule/evidence. Recovery Planning and Agentic
receive that context while structured scenario fields still drive the
deterministic recovery evaluator. Global Intelligence exposes controls for
live sync and each GDELT processing stage; the live sync is operator-triggered
and creates a local auditable snapshot rather than a background crawler.
Content Quality is a separate workbench for persisted article-text quality;
it does not classify event relevance or assess operational risk.

The Step 4 product flow now has a persisted joined-case handoff: the Agentic
trace resolves the same incident and operational assessment that the user
opened in Risk Management, then adds the indexed supplier-policy evaluation.
This is a source/evidence connection, not a risk score or an autonomous
action. Approved exposure/severity, mitigation, route/date, and post-approval
rules are still required before the UI can imply an end-to-end business action.

## Implemented in this improvement pass

| Area | Change | Benefit |
| --- | --- | --- |
| Shared operator orientation | Added one reusable status surface to all eight primary modules. | Every page now states its purpose, live state, last refresh, and recommended next action. |
| Dashboard | Added control-tower state derived from the four live summary sources. | Partial API failures, active risks, external signals, and healthy zero-risk state are distinguishable. |
| Knowledge & Documents | Added live register state and lifecycle-oriented status copy. | Operators can see whether the knowledge base is empty, pending indexing, or retrieval-ready before inspecting records. |
| Global Intelligence | Added active-stream state and refresh timestamp. | A blank table is explained as no matches, loading, or API failure instead of being ambiguous. |
| Content Quality | Added persisted-assessment state and review attention state. | Quality is clearly positioned as extraction integrity, separate from relevance and risk. |
| Risk Management | Added assessment-register state, execution state, and the count of persisted GDELT incidents available for assessment. | Operators can distinguish no saved incidents, no saved assessments, a running assessment, review-required records, and an API outage. |
| Supplier Intelligence | Added evidence-readiness state. | Recovery readiness is tied to indexed, consistent sources rather than document count alone. |
| Recovery Planning | Added scenario/evaluation state. | The user sees whether the scenario is ready, being evaluated, blocked, or has evidence-coverage warnings. |
| Agentic Control Centre | Added governance state, refresh timestamp, and a combined decision-case panel with GDELT, operational, and supplier-evidence status. | Pending human review is treated as the primary action; missing upstream evidence or supplier coverage is visible and approval is blocked. |
| Cross-page handoff | Added a Recovery Planning → Agentic scenario handoff, an incident register → Risk Management link, and backend resolution of persisted incident/assessment IDs inside the Agentic run. | Scenario values carry forward without inference, and the trace can show the same external incident, operational match, and supplier-policy evidence as one review case. |

## Flow corrections in progress

| Area | Current boundary | User-facing correction |
| --- | --- | --- |
| Global Intelligence incidents | Incident list/detail and GDELT stage controls are now bound; the incident drawer also shows content-quality/impact validation. | Manually verify the live populated flow and article-source failure states. |
| Risk Management | Correlates extracted incidents to operational entities and stores rule/evidence/status. Exposure/severity scoring is explicitly deferred; RAG is not part of this service. | Show exact match rule, matched attributes, and limitation before handoff; the persisted assessment is now resolved by Agentic when linked. |
| Recovery Planning | Deterministically compares indexed supplier document facts with an operator-entered scenario and can display carried incident-risk context. | Complete the shared decision case and approved route/date business rules. |
| Agentic Control Centre | Resolves the persisted GDELT incident and risk assessment, combines them with the Recovery Planning evaluator, stores the joined trace/recommendations, and pauses for a human decision. | Approve a business-impact/scoring policy and define post-approval consequences without exposing autonomous actions. |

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
- [x] Add UI controls for the existing GDELT live sync, local ingest,
  classification/relevance/fetch/context/extraction stages, with per-stage
  progress/results and clear source/freshness labels.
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

### 2026-11-29 — Live GDELT controls and evidence handoff made visible

- Added the live-source status/sync control before the existing GDELT stages;
  the page now distinguishes a fresh live snapshot from the local stored
  snapshot.
- Added incident-detail content-impact assessment display so users can see the
  quality gate, outcome, confidence, categories, reason codes, excerpts, and
  limitations behind an extracted incident.
- Added the Risk Management → Recovery Planning → Agentic context bridge for
  matched asset, rule, explanation, strength, and evidence count.
- Manual populated-flow review remains open; no live crawler or autonomous
  action was added.

### 2026-11-29 — Research Copilot route and provider settings

- Added the Research Copilot workbench with separate uploaded-document and
  public-research toggles, source cards, model display, and explicit loading/
  error states.
- Added the authenticated Settings → API Configuration path for workspace,
  OpenRouter, OpenAI, and Anthropic provider/model selection. Personal keys
  are sent only for the current request from the chat page and are not stored
  in browser storage.
- The page must show `[I#]` internal and `[P#]` public evidence separately and
  explain that public GDELT results may be metadata only. It must not imply
  that the assistant replaced deterministic risk/recovery decisions.
- Route-level interaction and real provider/network checks remain in the
  manual verification queue.

### 2026-11-29 — ResearchCopilot merge visual and contract repair

- Restored the main-branch visual contracts that had been replaced by older
  merge versions: Global Intelligence pipeline controls and stage cards,
  Agentic evidence/decision detail, Risk Management handoff context, the
  Recovery Planning handoff, and the Operational Supply Chain route/metric
  layout.
- Kept the co-pilot and provider changes; this was a targeted repair of the
  overlapping workflow files, not a removal of the new feature.
- Added the missing typed shipment fields and raised the per-component style
  budget only enough for the approved multi-surface dark design to build.
- Expanded the Agentic trace drawer to `1120px` on desktop so evidence
  coverage and supplier decision modes remain readable without collapsing into
  a narrow side panel.
- Browser-level verification still requires the supported API launcher on
  `http://127.0.0.1:8001` and a populated local session. Automated status:
  511 backend tests, 4 frontend tests, and a successful production build.

### 2026-11-29 — Pipeline result drawer and decision disclosure pass

- Replaced the inline success banner, raw JSON block, and plain live-snapshot
  footer in Global Intelligence with a compact status bar and a closable wide
  detail drawer. The drawer opens after a pipeline action and on the first
  Intelligence load when a persisted live snapshot exists.
- The drawer leads with business meaning and useful counters; technical JSON
  is still available behind an explicit technical-response disclosure for
  developers and support staff.
- Changed Agentic Control Centre supplier results and standard/expedited
  delivery-mode results to collapsed disclosure panels. Reviewers now open one
  supplier and one delivery mode at a time, so evidence does not create an
  uncontrolled wall of cards or shift the surrounding layout.
- Automated Angular build passed without component-style budget warnings.
  Manual confirmation remains: run a pipeline action, close/reopen both
  drawers, and expand each supplier/mode on a populated Agentic trace.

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
  outstanding; the frontend unit suite now passes with 4 tests.

## Verification baseline

- Angular production build: passed after the shared operator-status pass.
- Frontend tests: 4 passed after adding two shared operator-brief contract
  tests; route-level interaction coverage is still pending.
- Backend full suite for the current connected slice: `505 passed`.
- Live document reconciliation from the previous correction: `INDEXED`,
  `CONSISTENT`, 100 SQLite chunks, 100 vector chunks, zero missing and zero
  orphan vectors.

## Decision boundary

This backlog improves orientation, observability, and workflow clarity. It
does not authorize autonomous external actions, silent data mutation, a new
authentication model, or deployment. Those require explicit product and
environment decisions.
