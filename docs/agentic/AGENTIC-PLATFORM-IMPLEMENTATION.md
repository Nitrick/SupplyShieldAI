# Agentic AI Platform — Initial Implementation

Status: VERIFIED (combined persisted decision-case handoff; populated-case manual verification pending)

Product boundary: this verified slice is a governed decision-case wrapper
around the deterministic recovery evaluator. It now joins a persisted GDELT
incident, its persisted operational assessment, and indexed supplier evidence
when the request is opened from Risk Management. It is still not a
multi-agent reasoning system and it does not execute external actions.

## Objective and benefit

Provide a traceable orchestration layer after RAG 10.0. The first capability
prepares recovery proposals from current evidence and deterministic outcomes,
then pauses for Human Review. This gives operators a controlled agent surface
without introducing autonomous supplier commitments.

## Requirements

- Reuse the existing `RecoveryEvaluationService` as the only feasibility
  authority and never treat GDELT relevance as recovery feasibility.
- Resolve the persisted `incident_id`, `assessment_id`, and correlation IDs
  before the run is saved; retain the resolved incident and assessment
  snapshots in the trace for an auditable combined case.
- Keep a missing or inconsistent upstream case visible as `UNLINKED`,
  `REVIEW_REQUIRED`, or `BLOCKED`; never silently fall back to a supplier-only
  approval path when the production decision-case service is enabled.
- Persist run status, ordered steps, evidence references, recommendations,
  and approval decisions.
- Keep facts and deterministic evaluation separate from recommendations.
- Stop every proposal at `WAITING_FOR_APPROVAL`.
- Record explicit human approval or rejection before terminal completion.
- Do not execute external supplier, purchasing, logistics, or communication
  actions.
- Do not store credentials, prompts containing secrets, or full source
  documents in the agent trace.

## Scope and exclusions

In scope: persisted GDELT-to-operations context resolution, recovery-
preparation orchestration, SQLite-backed run traces, read/list/approval/delete APIs,
deterministic recommendation preparation, the approval-gated Angular control
surface, and tests.

Out of scope: autonomous actions, LLM-based feasibility decisions, replacing
Human Review, new external data connectors, and broader agent capabilities
such as monitoring, task assignment, and external tool execution.

## Architecture

```text
AgentRunRequest (scenario + persisted decision context)
       |
       +--> AgenticDecisionCaseService
       |       +--> GDELT incident repository
       |       +--> operational assessment repository
       |       +--> joined decision-case status/evidence
       |
       +--> EvidenceService / RecoveryEvaluationService
       |       +--> indexed supplier-policy evidence
       |       +--> deterministic outcome + source references
       |
       +--> recommendations (no external action)
       |
       +--> WAITING_FOR_APPROVAL
                  |
                  +--> APPROVE only when the combined case is ready
                  +--> human REJECT => CANCELLED
```

## What the user gets today

- Recovery Planning performs the supplier-policy comparison. Agentic runs the
  deterministic evaluator again for the same structured scenario so the
  governed run has its own persisted trace and current evidence result.
- The run records the evaluation steps, source references, rule-based
  recommendations, and a human approval or rejection comment.
- The free-text goal is retained as trace context. It is not interpreted by an
  LLM, and the current implementation does not use multiple agents.
- The run resolves persisted Risk Management context from the handoff:
  incident, assessment, correlation, matched entity, matching rule, explanation,
  and evidence count. The trace now displays the GDELT incident evidence and
  operational assessment alongside the supplier-policy evidence coverage and
  supplier/mode decisions.
- Approval is blocked when the combined case is unlinked, inconsistent, or
  missing supplier evidence. Risk severity remains the persisted value (often
  `UNASSESSED` because no approved scoring policy exists); the service does not
  invent a score, choose transport routes, or execute supplier/purchasing/
  logistics actions.

This boundary explains the current connection: Risk Management correlates
external incidents with operational records, and the Agentic decision-case
service resolves those persisted records together with the RAG evaluation.
GDELT is not fetched or re-extracted inside Agentic; it must first pass the
Global Intelligence pipeline and be persisted as an incident. Approved
exposure/severity, mitigation, route/date, and post-approval action rules are
still required before the product can recommend an end-to-end business action.

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Added Agentic run schemas for status, steps, approval, trace response, and request validation. | `backend/app/schemas/agentic.py` | Creates an explicit, reviewable contract for agent execution state. | Agentic service/API tests: 4 passed. |
| 2026-11-26 | Added SQLite-backed trace repository. | `backend/app/repositories/agentic_run_repository.py` | Preserves execution history across requests without storing source documents or secrets. | Agentic service/API tests: 4 passed. |
| 2026-11-26 | Added recovery-preparation workflow and additive API routes. | `backend/app/services/agentic_workflow_service.py`, `backend/app/api/routes/agentic.py`, dependencies, `main.py` | Reuses deterministic RAG decisions and enforces the approval gate. | Agentic API test: run, trace, reject flow passed. |
| 2026-11-26 | Added Angular Agentic Control Centre with run preparation, trace history, evidence coverage, recommendations, and approval/rejection controls. | `frontend/src/app/features/agentic-control-centre/`, `frontend/src/app/core/services/agentic.ts`, route/sidebar integration | Gives operators a usable review surface while preserving the backend approval boundary and no-action guarantee. | Angular production build and frontend tests passed. |
| 2026-11-28 | Clarified the current role of Agentic and accepted scenario handoff from Recovery Planning using router state. | Agentic and Recovery Planning Angular pages; workflow roadmap | The operator sees that Agentic adds a persisted trace and human decision around the deterministic recovery evaluation, and understands that risk assessment, LLM reasoning, and external actions are not part of this implementation. Scenario values are not added to the URL. | Angular production build passed with existing component-style warnings; manual route/handoff review pending. |
| 2026-11-29 | Added persisted incident-risk context to the Agentic request and trace. | `backend/app/schemas/agentic.py`, `frontend/src/app/core/models/agentic.models.ts`, Risk/Recovery/Agentic pages | The reviewer can see which incident-to-asset match led into the recovery scenario without allowing the trace to invent severity, feasibility, or an external action. | 505 backend tests; 4 frontend tests; Angular production build passed; populated manual handoff pending. |
| 2026-11-29 | Joined persisted GDELT incident, operational assessment, and supplier RAG evidence into an explicit decision case; blocked approval until the case is ready. | `backend/app/services/agentic_decision_case_service.py`, Agentic schemas/workflow/dependencies, Agentic and Risk UI | The Agentic trace now shows exactly which external incident, operational match, supplier documents, and supplier evaluations support the proposal. A direct/unlinked run is visible but cannot be approved by the production workflow. | 4 focused decision-case tests; 511 existing backend tests; 4 frontend tests; Angular production build passed. |
| 2026-11-30 | Added admin-authorized trace removal and explicit three-source linkage cards in the Agentic drawer. | `backend/app/repositories/agentic_run_repository.py`, `backend/app/services/agentic_workflow_service.py`, `backend/app/api/routes/agentic.py`, Agentic frontend, docs | Operators can remove an unwanted proposal without deleting upstream evidence, while the drawer explains exactly whether GDELT, operational assessment, and supplier RAG evidence are linked and why approval is blocked. | Agentic API/auth tests and full backend/frontend verification run after implementation. |

## Acceptance criteria

- [x] Agentic run calls the deterministic recovery evaluator.
- [x] Evidence references are carried into the trace steps.
- [x] Recommendations never change deterministic outcomes.
- [x] Every run waits for human approval before terminal completion.
- [x] Approval/rejection is persisted and visible through the trace API.
- [x] An administrator can remove an unwanted Agentic trace without deleting
  upstream evidence data.
- [x] No external supplier or recovery action is executed.
- [x] Angular controls expose the stable API contract and require a review comment before a decision.

## Next controlled increments

1. Run the populated manual flow: extract an incident, run Risk Management,
   carry the assessment through Recovery Planning, index supplier evidence,
   and confirm the Agentic drawer shows all three source groups.
2. Approve the exposure/severity and route/date business rules; the current
   system deliberately surfaces `UNASSESSED` instead of inventing a score.
3. Add explicit human-review task records and assignment metadata.
4. Add optional explanation generation only after deterministic results exist.
5. Add broader Agentic capabilities only after the joined trace and approval
   workflow is used and evaluated: read-only monitoring, review tasks, and
   optional explanation generation.

## Change log

### 2026-11-28 — Current product boundary made explicit

- Documented that the current workflow saves an audit/approval trace around a
  second deterministic recovery evaluation; it is not yet a multi-agent system
  or a connector to Risk Management.
- Recorded the missing incident-to-recovery business decision layer as a
  prerequisite for broader Agentic work.

### 2026-11-29 — Governed risk context carried into Agentic review

- Added optional decision-context fields for the persisted incident, risk
  assessment, correlation, matched entity, rule, strength, explanation, and
  evidence count.
- Recovery Planning now carries this context into Agentic Control Centre while
  keeping quantity, destination, required-by days, and feasibility explicit.
- The Agentic run remains a deterministic recovery trace and human approval
  gate. No LLM, multi-agent execution, severity score, route selection, or
  external action was introduced.

### 2026-11-29 — Combined decision case implemented

- Added `AgenticDecisionCaseService` to resolve the persisted GDELT incident
  and incident-to-operations assessment from the request context.
- Added incident and risk snapshots plus a combined readiness summary to the
  Agentic response. The RAG evaluator then adds indexed-document coverage and
  supplier evaluation counts to the same case.
- Added an approval guard: `APPROVE` is rejected unless the combined case is
  `READY_FOR_HUMAN_REVIEW`; `REJECT` remains available to authorized reviewers.
- The current local database has zero persisted incidents and assessments, so
  direct runs are intentionally shown as `UNLINKED` until the GDELT extraction
  and Risk Management stages produce a validated case.
