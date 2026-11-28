from decimal import Decimal

from app.repositories.agentic_run_repository import AgentRunRepository
from app.schemas.agentic import (
    AgentApprovalDecision,
    AgentApprovalRequest,
    AgentRunRequest,
    AgentRunStatus,
)
from app.schemas.recovery_evaluation import (
    RecoveryEvaluationResponse,
    RecoveryScenario,
)
from app.services.agentic_workflow_service import AgenticWorkflowService


def make_request():
    return AgentRunRequest(
        goal="Prepare a safe recovery proposal.",
        scenario=RecoveryScenario(
            material_name="Industrial Steel",
            requested_quantity=Decimal("150"),
            unit="kg",
            destination_region="India",
            required_by_days=6,
        ),
    )


class FakeEvaluationService:
    def evaluate(self, scenario):
        return RecoveryEvaluationResponse(
            scenario=scenario,
            suppliers_evaluated=0,
            results=[],
        )


def make_service(tmp_path):
    return AgenticWorkflowService(
        evaluation_service=FakeEvaluationService(),
        repository=AgentRunRepository(tmp_path / "agentic.db"),
    )


def test_agent_run_persists_trace_and_waits_for_approval(tmp_path):
    service = make_service(tmp_path)

    run = service.start_run(make_request())

    assert run.status == AgentRunStatus.WAITING_FOR_APPROVAL
    assert run.approval_required is True
    assert run.approval is None
    assert [step.kind.value for step in run.steps] == [
        "EVIDENCE_ANALYSIS",
        "DETERMINISTIC_RECOVERY_EVALUATION",
        "RECOMMENDATION_PREPARATION",
    ]
    assert service.get_run(run.run_id).run_id == run.run_id


def test_agent_run_requires_human_decision_before_completion(tmp_path):
    service = make_service(tmp_path)
    run = service.start_run(make_request())

    approved = service.approve_run(
        run.run_id,
        AgentApprovalRequest(
            decision=AgentApprovalDecision.APPROVE,
            comment="Reviewed the evidence-backed proposal.",
        ),
    )

    assert approved.status == AgentRunStatus.COMPLETED
    assert approved.approval.decision == AgentApprovalDecision.APPROVE
    assert approved.steps[-1].kind.value == "HUMAN_APPROVAL"


def test_agent_run_rejection_is_recorded_without_external_action(tmp_path):
    service = make_service(tmp_path)
    run = service.start_run(make_request())

    rejected = service.approve_run(
        run.run_id,
        AgentApprovalRequest(
            decision=AgentApprovalDecision.REJECT,
            comment="Supplier confirmation is not available.",
        ),
    )

    assert rejected.status == AgentRunStatus.CANCELLED
    assert rejected.approval.decision == AgentApprovalDecision.REJECT
