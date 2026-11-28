# RAG 9.4 — Deterministic Recovery Evaluation

Status: VERIFIED

## Objective and benefit

Convert validated supplier facts into repeatable recovery outcomes without
letting semantic similarity, an LLM, or an unstated assumption decide
feasibility. This makes decisions auditable, testable, and safe to use in
human approval workflows.

## Requirements

- Evaluate standard and expedited delivery independently.
- Apply explicit material, unit, region, lead-time, MOQ, and availability
  rules.
- Preserve approved outcome precedence: hard failure, insufficient evidence,
  conditional, then feasible.
- Keep supplier facts separate from deterministic interpretation.
- Require human confirmation for supplier-dependent conditions.
- Never infer stock, capacity, willingness, dispatch dates, or guarantees.

## Scope and exclusions

In scope: the existing recovery evaluation service, evaluation schemas,
constraint-level results, outcome explanations, and regression tests.

Out of scope: autonomous ordering, supplier commitments, LLM decision-making,
or changes to the synthetic recovery simulator.

## Existing reusable components

- `backend/app/services/recovery/evaluation_service.py`
- `backend/app/schemas/recovery_evaluation.py`
- `backend/tests/test_recovery_evaluation_service.py`

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Verified the existing deterministic recovery engine against the approved business rules; no duplicate evaluator was introduced. | `backend/app/services/recovery/evaluation_service.py`, `backend/tests/test_recovery_evaluation_service.py` | Preserves one authoritative decision path and avoids divergent business rules. | Recovery evaluation service suite: 16 passed; broader recovery/API set: 85 passed. |

## Acceptance criteria

- [x] All approved business-rule examples pass.
- [x] Constraint status and outcome precedence are covered by tests.
- [x] Standard and expedited results never overwrite each other.
- [x] Every conditional or insufficient result contains required action or
  missing information.
- [x] Existing recovery API and simulator tests remain green in the executed
  recovery regression set.
