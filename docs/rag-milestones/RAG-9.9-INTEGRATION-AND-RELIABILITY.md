# RAG 9.9 — Integration and Reliability

Status: VERIFIED

## Scope decision

The user approved proceeding through RAG 10.0 before Agentic AI. This record
defines the implemented additive reliability slice without changing the
current business contract.

## Approved implemented scope

- Read-only API-visible reconciliation of SQLite and vector chunk IDs.
- Preserve the existing idempotent, document-scoped re-index behavior.
- Keep reconciliation additive and separate from repair or deletion.
- Preserve compatibility across recovery, GDELT, Human Review, and simulator
  routes through the full regression suite.

## Deferred follow-up

- Automatic repair/re-index orchestration after drift detection.
- External-service timeout budgets and deployment-specific retry policies.
- Automated rollback across multiple persistence systems.

## Explicit exclusions pending approval

No replacement of existing stores, no new agent actions, no change to
deterministic recovery rules, and no breaking API migration is implied.

## Approval gate

The user approved proceeding through RAG 10.0 before Agentic AI. The scope is
limited to additive, read-only diagnostics and compatibility-preserving
integration controls.

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Added read-only SQLite/vector chunk reconciliation reporting `CONSISTENT` or `DRIFT_DETECTED` with missing/orphan IDs. | `backend/app/services/rag/reconciliation_service.py`, `backend/app/repositories/rag/document_repository.py`, `backend/app/repositories/rag/vector_repository.py`, `backend/app/api/routes/documents.py`, `backend/tests/test_index_reconciliation_service.py` | Makes stale-vector drift diagnosable before any repair or re-index action. | Reconciliation/readiness tests: 9 passed. |

## Acceptance criteria

- [x] SQLite remains authoritative for current chunk identity.
- [x] Vector drift is reported with deterministic missing/orphan IDs.
- [x] Reconciliation is read-only and cannot delete or repair data.
- [x] Existing idempotent re-index behavior remains regression-free.
- [x] Deferred repair automation is explicitly excluded from this milestone.
