# SupplyShieldAI Frontend Records

The Angular frontend is an evidence-oriented control surface over the existing
FastAPI contracts. It does not duplicate business rules or make recovery
decisions in the browser.

## Records

- [Frontend integration implementation](FRONTEND-INTEGRATION-IMPLEMENTATION.md)

## Current surfaces

- Knowledge & Documents — upload, semantic search, chunk, index, and inspect
  index reconciliation.
- Supplier Intelligence — source register and index-readiness view.
- Recovery Planning — deterministic recovery evaluation with constraints and
  source-backed result summaries.
- Agentic Control Centre — prepare a proposal, inspect the persisted trace,
  and approve or reject with a human comment.

The frontend calls the existing APIs and displays their status, evidence, and
limitations. No autonomous supplier, purchasing, logistics, or communication
action is exposed.
