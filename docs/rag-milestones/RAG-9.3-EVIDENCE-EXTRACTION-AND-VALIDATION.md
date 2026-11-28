# RAG 9.3 — Evidence Extraction and Validation

Status: VERIFIED

## Objective and benefit

Harden supplier evidence extraction so malformed, ambiguous, stale, or
untraceable source data is represented explicitly instead of being silently
coerced. This reduces false recovery decisions and gives operators a clear
reason to review or correct a document.

## Requirements

- Validate document and chunk structure before extracting any field.
- Reject partial extraction when a document contains a malformed chunk.
- Preserve document ID, chunk ID, filename, page, and source text for each
  extracted fact.
- Validate policy metadata and preserve missing, ambiguous, and conflicting
  values explicitly.
- Isolate invalid supplier documents from valid supplier documents.
- Do not infer facts that are absent from indexed evidence.

## Scope and exclusions

In scope: `EvidenceService`, evidence schemas, provenance validation, policy
metadata validation, edge-case tests, and documentation.

Out of scope: changing recovery business rules, changing GDELT or Human Review,
adding autonomous supplier actions, or replacing the existing RAG store.

## Existing reusable components

- `backend/app/services/recovery/evidence_service.py`
- `backend/app/schemas/recovery_evidence.py`
- `backend/app/schemas/recovery_evaluation.py`
- `backend/app/repositories/rag/document_repository.py`

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Removed duplicate coverage/evidence model declarations and consolidated duplicate imports. | `backend/app/schemas/recovery_evaluation.py`, `backend/app/schemas/recovery_evidence.py` | Restores Pydantic class identity and preserves coverage validators. | 33 focused; 62 related; 16 recovery; 487 complete-tree tests passed. |
| 2026-11-26 | Added document-level provenance hardening for duplicate chunk IDs, invalid optional chunk indexes, and invalid/non-finite retrieval diagnostics. | `backend/app/services/recovery/evidence_service.py`, `backend/tests/test_recovery_evidence_service.py` | Prevents ambiguous source references and invalid diagnostic metadata from entering evidence extraction while preserving existing chunking behavior. | Evidence service/model suite: 56 passed. |
| 2026-11-26 | Completed the broader recovery/API and full-tree regression pass. | Recovery/evidence/API services and complete test trees | Demonstrates that extraction hardening did not regress deterministic recovery, APIs, GDELT, Human Review, or the simulator. | Recovery/evidence/API: 86 passed; complete backend/root trees: 494 passed. |

## Acceptance criteria

- [x] Every covered malformed chunk case has a deterministic unreadable reason.
- [x] Provenance references cannot point to a different parent document.
- [x] Duplicate chunk IDs and invalid optional provenance metadata are rejected
  at document level.
- [x] Invalid policy metadata is isolated without aborting other suppliers.
- [x] Coverage invariants remain enforced.
- [x] Existing RAG 8 and 9.2.8 behavior remains regression-free across the
  complete backend/root test trees.

## Remaining verification record

Commands and actual results are appended here as implementation proceeds. A
passing result must include the executed command, test count, warnings, and
environment assumptions.
