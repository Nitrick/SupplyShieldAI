# RAG 9.7 — Testing and Real-Data Validation

Status: VERIFIED

## Objective and benefit

Demonstrate that the RAG recovery path works beyond isolated unit tests. The
milestone creates repeatable regression, integration, and real-data evidence so
future changes can be reviewed against known behavior.

## Requirements

- Run focused, related, recovery, and complete regression suites.
- Validate the current indexed supplier policies without inventing facts.
- Exercise empty, malformed, stale, conflicting, and valid evidence paths.
- Record commands, actual outputs, warnings, blockers, and environment notes.
- Preserve a reproducible baseline and avoid destructive database resets.

## Scope and exclusions

In scope: test fixtures, regression suites, real-data validation scripts or
reports, and reproducibility documentation.

Out of scope: production deployment claims, destructive data cleanup, or
unapproved external data-source changes.

## Implementation log

| Date | Change | Files / scope | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Created milestone-level verification records and added RAG 9.3/RAG 9.5 regression coverage. | `docs/rag-milestones/`, recovery evidence tests | Makes future changes reviewable and prevents undocumented behavior drift. | Evidence/model: 56 passed; recovery/API: 85 passed. |
| 2026-11-26 | The RAG 9.2.8 correction has a separate [test report](../../reports/RAG_9_2_8_TEST_REPORT.md). | RAG 9.2.8 test evidence | Preserves the original focused and complete-suite evidence. | Complete backend/root trees: 487 passed before RAG 9.3 additions. |
| 2026-11-26 | Ran the recovery extraction/evaluation path against the current SQLite indexed supplier policies. | `data/rag/database/documents.db`, `data/rag/extracted/` | Confirms real evidence is used without inventing delivery regions or availability. | 3 indexed documents scanned; 3 supplier documents identified; outcomes: all standard `INFEASIBLE`; expedited `CONDITIONAL`, `INSUFFICIENT_EVIDENCE`, `CONDITIONAL` in document order. |
| 2026-11-26 | Ran the complete backend/root regression trees after RAG 9.3–9.5 changes. | `backend/tests`, `tests` | Provides the repeatable cross-feature regression gate before production-readiness work. | 494 passed, 3 dependency/cache warnings. |
| 2026-11-26 | Attempted repository-wide Python compilation. | `backend/app`, `backend/tests` | Checks syntax without claiming runtime behavior. | BLOCKED only by permission errors replacing pre-existing GDELT `.pyc` files; pytest itself passed. |

## Acceptance criteria

- [x] Focused and related suites are repeatably green.
- [x] Complete regression result is recorded with actual output.
- [x] Real indexed supplier documents produce evidence and outcomes consistent
  with their actual policy text.
- [x] Any environment blocker is documented separately from product failure.
