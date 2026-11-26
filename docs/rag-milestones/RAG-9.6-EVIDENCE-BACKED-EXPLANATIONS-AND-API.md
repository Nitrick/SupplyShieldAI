# RAG 9.6 — Evidence-Backed Explanations and API

Status: VERIFIED

## Objective and benefit

Make recovery responses understandable to operators while keeping the
explanation tied to the deterministic result and its evidence. This supports
review, audit, UI rendering, and future agent orchestration without allowing
free-form text to override the decision engine.

## Requirements

- Return a stable response contract for scenario, coverage, suppliers, modes,
  constraints, outcomes, actions, missing information, and references.
- Include source-backed explanations for each material finding.
- Distinguish facts, interpretations, missing evidence, and required human
  confirmations.
- Preserve API compatibility and explicit error handling.
- If an LLM is introduced later, constrain it to explanation generation.

## Scope and exclusions

In scope: response schemas, API serialization, explanation consistency,
traceability, and API tests.

Out of scope: LLM feasibility decisions, autonomous actions, or frontend
redesign.

## Existing reusable components

- `backend/app/schemas/recovery_evaluation.py`
- `backend/app/api/routes/recovery.py`
- `backend/tests/test_recovery_evaluation_api.py`

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Confirmed the existing response schemas and API route already expose deterministic constraint explanations, coverage, required actions, missing information, and source references. | `backend/app/schemas/recovery_evaluation.py`, `backend/app/api/routes/recovery.py`, `backend/tests/test_recovery_evaluation_api.py` | Establishes the current contract before any compatibility-sensitive expansion. | Recovery/API regression set: 85 passed. |

## Acceptance criteria

- [x] API responses serialize the current evidence and coverage fields
  consistently.
- [x] Explanations point to source references or explicitly state missing
  evidence.
- [x] HTTP status behavior remains backward compatible in the executed API
  suite.
- [x] API tests cover the current insufficient, conditional, unavailable, and
  traceability contract cases.
