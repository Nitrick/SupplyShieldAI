from datetime import datetime, timezone

from app.repositories.agentic_run_repository import AgentRunRepository
from app.schemas.agentic import (
    AgentApproval,
    AgentApprovalDecision,
    AgentApprovalRequest,
    AgentDecisionCase,
    AgentRunRequest,
    AgentRunResponse,
    AgentRunStatus,
    AgentStep,
    AgentStepKind,
)
from app.schemas.recovery_evidence import RecoveryOutcome
from app.services.recovery.evaluation_service import (
    RecoveryEvaluationService,
)
from app.services.agentic_decision_case_service import (
    AgenticDecisionCaseService,
    ResolvedAgentContext,
)


class AgenticWorkflowService:
    """Prepare evidence-backed recovery proposals for human approval."""

    def __init__(
        self,
        evaluation_service: RecoveryEvaluationService,
        repository: AgentRunRepository,
        decision_case_service: AgenticDecisionCaseService | None = None,
    ):
        self.evaluation_service = evaluation_service
        self.repository = repository
        self.decision_case_service = decision_case_service

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    @staticmethod
    def _references(evaluation):
        references = []
        seen = set()

        for result in evaluation.results:
            for mode in (result.standard, result.expedited):
                for constraint in mode.constraints:
                    for reference in constraint.references:
                        key = (
                            reference.document_id,
                            reference.chunk_id,
                            reference.field_name,
                        )

                        if key not in seen:
                            seen.add(key)
                            references.append(reference)

        return references

    @staticmethod
    def _recommendations(
        evaluation,
        decision_case: AgentDecisionCase | None = None,
    ) -> list[str]:
        recommendations = []

        if decision_case is not None:
            if decision_case.status == "BLOCKED":
                recommendations.append(
                    "Do not approve this proposal until the combined evidence "
                    "case is unblocked."
                )
            elif decision_case.status != "READY_FOR_HUMAN_REVIEW":
                recommendations.append(
                    "Keep the proposal in human review until the linked GDELT "
                    "incident and operational assessment are confirmed."
                )

        for result in evaluation.results:
            for mode in (result.standard, result.expedited):
                label = (
                    f"{result.supplier_name} / {mode.mode.value}"
                )

                if mode.outcome == RecoveryOutcome.FEASIBLE:
                    recommendations.append(
                        f"Prepare {label} for human and supplier "
                        "confirmation; no commitment has been made."
                    )
                elif mode.outcome == RecoveryOutcome.CONDITIONAL:
                    recommendations.append(
                        f"Review {label} and resolve the listed supplier "
                        "confirmations or exceptions."
                    )
                elif mode.outcome == RecoveryOutcome.INSUFFICIENT_EVIDENCE:
                    recommendations.append(
                        f"Collect the missing evidence for {label} before "
                        "considering a recovery action."
                    )

        if not recommendations:
            recommendations.append(
                "No recovery proposal was prepared because the available "
                "evidence contains no actionable supplier mode."
            )

        return recommendations

    def _save_step(
        self,
        run: AgentRunResponse,
        kind: AgentStepKind,
        status: AgentRunStatus,
        summary: str,
        evidence_references=None,
    ) -> None:
        now = self._now()
        run.steps.append(
            AgentStep(
                kind=kind,
                status=status,
                summary=summary,
                started_at=now,
                completed_at=now,
                evidence_references=evidence_references or [],
            )
        )
        run.updated_at = now
        self.repository.save(run)

    def start_run(self, request: AgentRunRequest) -> AgentRunResponse:
        resolution: ResolvedAgentContext | None = None
        if self.decision_case_service is not None:
            resolution = self.decision_case_service.resolve(
                request.decision_context
            )

        run = AgentRunResponse(
            goal=request.goal.strip(),
            scenario=request.scenario,
            decision_context=resolution.context if resolution else request.decision_context,
            decision_case=resolution.decision_case if resolution else None,
            status=AgentRunStatus.RUNNING,
            approval_required=True,
        )
        self.repository.save(run)

        try:
            self._save_step(
                run,
                AgentStepKind.EVIDENCE_ANALYSIS,
                AgentRunStatus.RUNNING,
                (
                    "Inspecting the linked GDELT incident, operational "
                    "assessment, and current indexed supplier evidence."
                    if resolution and resolution.decision_case.intelligence_linked
                    else "Inspecting current indexed supplier evidence; no "
                    "validated GDELT/risk case is linked."
                ),
            )

            evaluation = self.evaluation_service.evaluate(
                request.scenario
            )
            references = self._references(evaluation)

            self._save_step(
                run,
                AgentStepKind.DETERMINISTIC_RECOVERY_EVALUATION,
                AgentRunStatus.COMPLETED,
                "Deterministic recovery evaluation completed; no agent "
                "decision replaced the evaluator.",
                references,
            )

            run.recovery_evaluation = evaluation
            if resolution and self.decision_case_service is not None:
                run.decision_case = self.decision_case_service.merge_evaluation(
                    resolution,
                    evaluation,
                )
            run.recommendations = self._recommendations(
                evaluation,
                run.decision_case,
            )
            run.status = AgentRunStatus.WAITING_FOR_APPROVAL
            run.updated_at = self._now()
            self.repository.save(run)

            self._save_step(
                run,
                AgentStepKind.RECOMMENDATION_PREPARATION,
                AgentRunStatus.WAITING_FOR_APPROVAL,
                "Prepared reviewable recommendations; no external action "
                "was executed.",
                references,
            )

            return run

        except Exception as exc:
            run.status = AgentRunStatus.FAILED
            run.updated_at = self._now()
            self.repository.save(run)
            self._save_step(
                run,
                AgentStepKind.FAILURE,
                AgentRunStatus.FAILED,
                f"Agent run failed before approval: {exc}",
            )
            raise RuntimeError(
                "Agentic recovery preparation failed."
            ) from exc

    def get_run(self, run_id: str) -> AgentRunResponse | None:
        return self.repository.get(run_id)

    def list_runs(self) -> list[AgentRunResponse]:
        return self.repository.list()

    def delete_run(self, run_id: str) -> None:
        """Remove a trace without touching any upstream evidence records."""
        if not self.repository.delete(run_id):
            raise ValueError("Agent run not found.")

    def approve_run(
        self,
        run_id: str,
        request: AgentApprovalRequest,
    ) -> AgentRunResponse:
        run = self.repository.get(run_id)

        if run is None:
            raise ValueError("Agent run not found.")

        if run.status != AgentRunStatus.WAITING_FOR_APPROVAL:
            raise ValueError(
                "Only agent runs waiting for approval can be decided."
            )

        if (
            request.decision == AgentApprovalDecision.APPROVE
            and run.decision_case is not None
            and run.decision_case.status != "READY_FOR_HUMAN_REVIEW"
        ):
            raise ValueError(
                "Approval is blocked until the combined decision case is "
                "READY_FOR_HUMAN_REVIEW."
            )

        run.approval = AgentApproval(
            decision=request.decision,
            comment=request.comment.strip(),
        )
        run.status = (
            AgentRunStatus.COMPLETED
            if request.decision == AgentApprovalDecision.APPROVE
            else AgentRunStatus.CANCELLED
        )
        run.updated_at = self._now()

        self._save_step(
            run,
            AgentStepKind.HUMAN_APPROVAL,
            run.status,
            (
                "Human approval recorded. No external supplier or recovery "
                "action was executed by the agent."
            ),
        )

        return run
