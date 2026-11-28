# Step 2 — Operational Supply-Chain Model

Date: 2026-11-27  
Status: IMPLEMENTED — automated verification passed; manual user validation next

## User value

The application now has a visible operational-data boundary. It can show what
the local dataset contains, whether references are valid, how fresh the latest
record is, and which operational constraints deserve attention before a risk
or recovery decision is made.

This is not live-data integration yet. The current source is the local sample
dataset, and the UI deliberately marks it `LOCAL_SAMPLE` and `STALE` because
its latest record is older than the configured seven-day freshness threshold.

## Implemented model boundary

The read-only operational contract covers:

- suppliers;
- products/materials;
- supplier-product links;
- locations;
- inventory positions and available quantity;
- purchase orders;
- shipments, delayed status, route, transport mode, and schedule metadata;
- production orders;
- bill-of-material dependencies;
- existing risk events and downstream operational summaries.

The service validates required collections, duplicate IDs, and cross-entity
references. It does not repair records, infer missing values, place orders, or
alter inventory.

### How this model fits the product flow

The model is the operational-data foundation used by current incident
correlation. It is not itself a risk score or recovery planner. Risk Management
correlates extracted GDELT incidents with these normalized records and stores
matches/evidence; it currently leaves exposure and severity as `UNASSESSED`.
Supplier-document RAG remains a separate evidence authority used by Recovery
Planning to check supplier policy constraints, but the connected slice passes
persisted incident/risk identifiers into Recovery Planning and the Agentic
trace. It does not merge RAG similarity into an operational risk score.

The local operational snapshot therefore helps verify that operational facts
are present, linked, and fresh enough to interpret. Shipment records now make
their route coverage, transport mode, planned/actual dates, transit duration,
and schedule variance visible. This is descriptive operational evidence, not
yet an optimizer that chooses a route or produces five/ten-day recovery plans;
those belong to the planned Step 4 business-decision layer.

## Backend API

- `GET /api/operations/summary`
- `POST /api/operations/refresh`
- `GET /api/operations/suppliers`
- `GET /api/operations/inventory`
- `GET /api/operations/shipments`
- `GET /api/operations/purchase-orders`

All operations routes require an authenticated user through the Step 1B API
security boundary.

The summary includes:

- source mode, path, snapshot hash, load time, latest record time, age, and
  freshness status;
- validation status, errors, warnings, collections checked, and records
  checked;
- inventory totals and low-stock positions;
- shipment and purchase-order counts;
- route coverage, transport-mode counts, average transit days, and schedule
  metadata for each shipment;
- active production quantity;
- open operational risk events.

## Frontend

- Added `/operations` as a new dark enterprise workbench.
- Added a shared operational status brief.
- Added source freshness, dataset hash, and validation visibility.
- Added supplier, inventory, and shipment tables with explicit status badges.
- Centralized the Angular API base URL at
  `frontend/src/app/core/config/api-config.ts` and aligned local development
  to backend port `8001`.

## Automated verification

- Operational service/API tests: 6 passed.
- Complete backend regression after this step: 500 passed, 2 dependency
  warnings.
- Frontend tests: 4 passed.
- Angular production build: passed with existing component-style budget
  warnings.

## Manual test guide

Use the backend running on `http://127.0.0.1:8001` and the frontend at
`http://127.0.0.1:4200`.

1. Sign in with an existing local user.
2. Open **Operational Supply Chain** from the left navigation, or open
   `http://127.0.0.1:4200/operations`.
3. Confirm the source badge says `LOCAL SAMPLE` and freshness says `STALE`.
   This is expected and proves the page is not presenting old data as live.
4. Confirm the summary shows two suppliers, two inventory positions, one
   low-stock position, one delayed shipment, and one open operational risk.
5. Confirm the inventory table identifies `LOC-002` as low stock with 15
   available units.
6. Confirm the shipment table shows `SHIP-001` as delayed.
7. Click **Refresh model** and confirm the timestamp/hash refreshes without
   changing the source classification.
8. Open Swagger and call `/api/operations/inventory?low_stock_only=true`;
   expect one result.
9. Call `/api/operations/summary` without a token; expect `401`.

## Next step

The next implementation is Step 3: open/free live-data adapters with explicit
source licensing, freshness, provenance, validation, and failure states. The
operational model must remain the normalized destination; external feeds must
not be chunked as if they were supplier documents.

## Flow review addendum — 2026-11-28

- Confirmed the external-signal/operations path and supplier-policy RAG path
  now have an explicit identifier handoff through Risk Management, Recovery
  Planning, and Agentic Control Centre; the decision case is not yet shared.
- Global Intelligence now binds the persisted incident list and detail API;
  the GDELT import/classification/relevance/article-processing/extraction
  APIs are now exposed through the pipeline workbench with status/results.
- The risk page now explains its current correlation-only scope and links to
  the incident, operations, and recovery pages.
- Recovery Planning can carry its structured scenario through Angular
  navigation state into Agentic Control Centre. The Agentic page now explains
  that it saves a governed trace around a second deterministic evaluation and
  retains persisted incident/risk context without inventing scenario values.
- Shipment UI/API records now show route, transport, dates, transit duration,
  schedule variance, and explicit route-data gaps.
- Manual validation of the local Step 2 sample is still required; this addendum
  does not mark Step 2 accepted or live-data integration complete.
