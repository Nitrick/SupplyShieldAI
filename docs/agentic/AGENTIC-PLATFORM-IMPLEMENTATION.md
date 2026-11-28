# Agentic AI Platform — Initial Implementation

Status: VERIFIED (initial recovery-preparation scope)

Product boundary: this verified slice is a governed wrapper around the
deterministic recovery evaluator. It does not yet constitute a multi-agent
reasoning system or an end-to-end incident-to-recovery business workflow.

## Objective and benefit

Provide a traceable orchestration layer after RAG 10.0. The first capability
prepares recovery proposals from current evidence and deterministic outcomes,
then pauses for Human Review. This gives operators a controlled agent surface
without introducing autonomous supplier commitments.

## Requirements

- Reuse the existing `RecoveryEvaluationService` as the only feasibility
  authority.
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

In scope: recovery-preparation orchestration, SQLite-backed run traces,
read/list/approval APIs, deterministic recommendation preparation, the
approval-gated Angular control surface, and tests.

Out of scope: autonomous actions, LLM-based feasibility decisions, replacing
Human Review, new external data connectors, and broader agent capabilities
such as monitoring, task assignment, and external tool execution.

## Architecture

```text
AgentRunRequest
       |
       v
AgenticWorkflowService
       |
       +--> EvidenceService / RecoveryEvaluationService
       |          |
       |          +--> deterministic outcome + source references
       |
       +--> recommendation preparation (no external action)
       |
       +--> WAITING_FOR_APPROVAL
                  |
                  +--> human APPROVE => COMPLETED
                  +--> human REJECT  => CANCELLED
```

## What the user gets today

- Recovery Planning performs the supplier-policy comparison. Agentic runs the
  deterministic evaluator again for the same structured scenario so the
  governed run has its own persisted trace and current evidence result.
- The run records the evaluation steps, source references, rule-based
  recommendations, and a human approval or rejection comment.
- The free-text goal is retained as trace context. It is not interpreted by an
  LLM, and the current implementation does not use multiple agents.
- The run does not read Risk Management assessments, correlate a selected
  incident, calculate operational impact, choose transport routes, or execute
  supplier/purchasing/logistics actions.

This boundary explains why Risk Management and RAG appear separate: Risk
Management currently correlates external incidents with operational records;
RAG currently supports supplier-policy recovery evaluation. Connecting those
outputs requires the planned business-decision layer and approved rules.

## Implementation log

| Date | Change | Files | Why / benefit | Verification |
| --- | --- | --- | --- | --- |
| 2026-11-26 | Added Agentic run schemas for status, steps, approval, trace response, and request validation. | `backend/app/schemas/agentic.py` | Creates an explicit, reviewable contract for agent execution state. | Agentic service/API tests: 4 passed. |
| 2026-11-26 | Added SQLite-backed trace repository. | `backend/app/repositories/agentic_run_repository.py` | Preserves execution history across requests without storing source documents or secrets. | Agentic service/API tests: 4 passed. |
| 2026-11-26 | Added recovery-preparation workflow and additive API routes. | `backend/app/services/agentic_workflow_service.py`, `backend/app/api/routes/agentic.py`, dependencies, `main.py` | Reuses deterministic RAG decisions and enforces the approval gate. | Agentic API test: run, trace, reject flow passed. |
| 2026-11-26 | Added Angular Agentic Control Centre with run preparation, trace history, evidence coverage, recommendations, and approval/rejection controls. | `frontend/src/app/features/agentic-control-centre/`, `frontend/src/app/core/services/agentic.ts`, route/sidebar integration | Gives operators a usable review surface while preserving the backend approval boundary and no-action guarantee. | Angular production build and frontend tests passed. |
| 2026-11-28 | Clarified the current role of Agentic and accepted scenario handoff from Recovery Planning using router state. | Agentic and Recovery Planning Angular pages; workflow roadmap | The operator sees that Agentic adds a persisted trace and human decision around the deterministic recovery evaluation, and understands that risk assessment, LLM reasoning, and external actions are not part of this implementation. Scenario values are not added to the URL. | Angular production build passed with existing component-style warnings; manual route/handoff review pending. |

## Acceptance criteria

- [x] Agentic run calls the deterministic recovery evaluator.
- [x] Evidence references are carried into the trace steps.
- [x] Recommendations never change deterministic outcomes.
- [x] Every run waits for human approval before terminal completion.
- [x] Approval/rejection is persisted and visible through the trace API.
- [x] No external supplier or recovery action is executed.
- [x] Angular controls expose the stable API contract and require a review comment before a decision.

## Next controlled increments

1. Complete the operational model's manual validation and the live/free-data
   stage before introducing risk inputs to this workflow.
2. Define and verify the business-decision layer that connects an incident,
   operational impact, supplier evidence, and recovery scenario.
3. Add read-only risk-monitoring inputs while preserving source provenance.
4. Add explicit human-review task records and assignment metadata.
5. Add optional explanation generation only after deterministic results exist.
6. Add broader Agentic capabilities only after the initial trace and approval
   workflow is used and evaluated: read-only monitoring, review-task records,
   and optional explanation generation.

## Change log

### 2026-11-28 — Current product boundary made explicit

- Documented that the current workflow saves an audit/approval trace around a
  second deterministic recovery evaluation; it is not yet a multi-agent system
  or a connector to Risk Management.
- Recorded the missing incident-to-recovery business decision layer as a
  prerequisite for broader Agentic work.
