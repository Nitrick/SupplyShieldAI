# SupplyShieldAI demo deployment checklist

This is the manual acceptance guide for the deployed demo. Codex will carry
out the deployment steps after the API host and provider access are available.

## 1. Streamlit wrapper and UI

**Where:** the deployed Streamlit app URL.

**Do:** open the app in a fresh browser session and sign in.

**Expect:** the current Angular login screen and the same dashboard, navigation,
colors, labels, and page workflows as the local application. Streamlit's own
navigation should not replace the application sidebar.

## 2. Authentication and role controls

**Where:** the login screen and role-protected API routes.

**Do:** sign in with the provisioned ADMIN account; then sign in with a
non-admin account and attempt an admin-only action.

**Expect:** valid credentials open the app, expired/invalid credentials are
rejected, and the non-admin role cannot perform admin-only actions. No
development account or shared default password is shipped.

## 3. API connectivity and page loading

**Where:** dashboard, Global Intelligence, Content Quality, Risk Management,
Supplier Intelligence, Recovery Planning, Knowledge & Documents, Operations,
and Agentic Control Centre.

**Do:** visit each page, refresh the browser, and inspect its first-load data.

**Expect:** browser requests use the public HTTPS API URL. No request targets
localhost or 127.0.0.1; no CORS or mixed-content errors occur. Historical
GDELT data remains labeled as a snapshot, and operational sample data remains
labeled according to its current freshness metadata.

## 4. Document storage and indexing

**Where:** Knowledge & Documents and Supplier Intelligence.

**Do:** upload a synthetic supplier document, inspect its record, chunk it,
index it, search for a phrase, and open the consistency/index report.

**Expect:** each action reports a meaningful status; the same document name
and ID appear in the details; chunk counts and vector counts reconcile; the
search result points back to the document. Indexing requires the API host to
reach Ollama with the configured embedding model.

## 5. Recovery and controlled agent flow

**Where:** Recovery Planning and Agentic Control Centre.

**Do:** evaluate the supplied scenario, prepare a proposal, inspect the trace,
and record a human approval/rejection reason.

**Expect:** deterministic evaluation produces the current recommendation
shape; the agent trace pauses for human review; approval/rejection persists
after navigating away and back. The agent does not execute supplier, stock,
dispatch, or purchasing actions.

## 6. Persistence after restart

**Where:** API host and the deployed browser app.

**Do:** after creating the synthetic document and agent trace, restart the API
service and revisit the document and trace.

**Expect:** authentication, uploaded files, extracted text, document/chunk
metadata, Chroma vectors, and agent traces remain available from the attached
durable volumes. If a record disappears, the service is not using the expected
persistent mount and deployment acceptance fails.

## 7. Expected deployment checks

- GET /api/health returns HTTP 200.
- GET /api/health/ready returns HTTP 200 after storage initialization.
- The browser's network panel shows HTTPS API requests to the configured host.
- The Streamlit app and API logs show no startup, CORS, missing-model, or
  permission errors.
- No local database, user upload, JWT secret, or password was published as a
  deployment artifact.
