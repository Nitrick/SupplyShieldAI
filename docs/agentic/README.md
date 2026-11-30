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
- `DELETE /api/agentic/runs/{run_id}` — remove one trace row from Agentic
  history (`ADMIN` only when API authorization is enabled). This does not
  delete GDELT events, operational records, supplier documents, chunks, or
  vectors.
- `POST /api/agentic/runs/{run_id}/approval` — record human approval or
  rejection.

## Safety boundary

Every run calls `RecoveryEvaluationService` for the actual recovery outcome.
The Agentic layer can only prepare recommendations and then enters
`WAITING_FOR_APPROVAL`. Approval records are persisted as part of the trace;
they do not themselves execute a supplier or recovery action.

The UI shows the three decision-case links separately: validated GDELT
intelligence, the incident-to-operations assessment, and supplier evidence
from the indexed RAG register. `UNLINKED`, `REVIEW_REQUIRED`, and `BLOCKED`
are intentional safety states; they explain why approval is unavailable rather
than allowing a supplier-only proposal to look like a complete business case.

## Manual verification

1. Sign in as an `ADMIN`, open Agentic Control Centre, and select a trace.
2. Confirm the drawer shows `Persisted trace`, the three source cards, the
   review reasons, required actions, supplier references, and the decision
   state.
3. For a `READY_FOR_HUMAN_REVIEW` case, both **Approve proposal** and **Reject
   proposal** are available after a review comment is entered. For an
   `UNLINKED`, `REVIEW_REQUIRED`, or `BLOCKED` case, approval is visibly
   disabled and the missing link/action is shown.
4. Select **Remove proposal**, confirm inside the drawer, refresh history, and
   verify that only the Agentic trace disappeared. The source registers and
   uploaded evidence must remain unchanged.
5. Resize the browser to a narrow viewport and verify the trace, source cards,
   action buttons, user menu, and operational counts remain readable without
   horizontal page overflow.
