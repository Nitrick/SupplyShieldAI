# SupplyShieldAI Agentic AI Records

The Agentic AI implementation is intentionally gated by deterministic RAG
evaluation and human approval. Agents may coordinate evidence analysis,
prepare recovery scenarios, summarize results, and produce recommendations.
They may not invent supplier facts, override recovery outcomes, place orders,
contact suppliers, or execute external actions without an explicitly approved
future capability.

## Records

- [Agentic platform implementation](AGENTIC-PLATFORM-IMPLEMENTATION.md)

## Current API

- `POST /api/agentic/runs` — prepare an evidence-backed recovery proposal.
- `GET /api/agentic/runs` — list persisted execution traces.
- `GET /api/agentic/runs/{run_id}` — inspect one trace.
- `POST /api/agentic/runs/{run_id}/approval` — record human approval or
  rejection.

## Safety boundary

Every run calls `RecoveryEvaluationService` for the actual recovery outcome.
The Agentic layer can only prepare recommendations and then enters
`WAITING_FOR_APPROVAL`. Approval records are persisted as part of the trace;
they do not themselves execute a supplier or recovery action.
