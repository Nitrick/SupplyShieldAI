# RAG 9.5 — RAG Retrieval Integration

Status: VERIFIED

## Objective and benefit

Connect recovery evaluation to the existing document lifecycle and retrieval
architecture so only current, indexed supplier evidence can influence an
evaluation. This keeps recovery decisions tied to traceable source documents
and prevents stale vectors or non-indexed files from appearing current.

## Requirements

- Treat SQLite document lifecycle state as authoritative.
- Use only `INDEXED` documents as current evidence.
- Preserve source document and chunk identifiers through retrieval and
  extraction.
- Keep distance/similarity as diagnostic metadata only.
- Prevent retrieval failures from becoming fabricated supplier facts.

## Scope and exclusions

In scope: `RetrievalService`, document repository lifecycle filtering,
evidence-service integration, traceability, and retrieval tests.

Out of scope: changing embedding models, changing Chroma collection identity,
or ranking suppliers by similarity.

## Existing reusable components

- `backend/app/services/rag/retrieval_service.py`
- `backend/app/repositories/rag/document_repository.py`
- `backend/app/repositories/rag/vector_repository.py`
- `backend/app/services/recovery/evidence_service.py`

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Added a defensive `INDEXED` lifecycle filter at the evidence-service boundary and a regression test for a repository returning a stale `PENDING` record. | `backend/app/services/recovery/evidence_service.py`, `backend/tests/test_recovery_evidence_service.py` | Ensures non-current documents cannot influence recovery evidence even if a repository adapter violates its filtered-list contract. | Evidence/recovery/API set: 85 passed. |
| 2026-11-26 | Added an explicit coverage warning when no current indexed documents are available. | `backend/app/services/recovery/evidence_service.py`, `backend/tests/test_recovery_evidence_service.py` | Makes stale/empty retrieval state visible instead of returning an unexplained empty supplier set. | Evidence/recovery/API set: 86 passed; complete trees: 494 passed. |

## Acceptance criteria

- [x] Non-`INDEXED` documents are excluded in the recovery evidence path.
- [x] Returned references identify the exact source chunk.
- [x] Retrieval diagnostics never change deterministic feasibility.
- [x] Missing or stale retrieval data produces an explicit unavailable
  coverage warning for the current recovery evidence path.
