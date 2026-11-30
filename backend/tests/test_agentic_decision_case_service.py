from decimal import Decimal

import pytest

from app.repositories.agentic_run_repository import AgentRunRepository
from app.schemas.agentic import (
    AgentApprovalDecision,
    AgentApprovalRequest,
    AgentDecisionContext,
    AgentRunRequest,
)
from app.schemas.recovery_evaluation import (
    EvidenceCoverage,
    RecoveryEvaluationResponse,
    RecoveryScenario,
    SupplierRecoveryResult,
    DeliveryModeEvaluation,
)
from app.schemas.recovery_evidence import (
    DeliveryMode,
    RecoveryOutcome,
)
from app.services.agentic_decision_case_service import (
    AgenticDecisionCaseService,
)
from app.services.agentic_workflow_service import AgenticWorkflowService


class FakeIncidentRepository:
    def __init__(self, incident):
        self.incident = incident

    def get_incident(self, incident_id):
        if self.incident and self.incident["incident_id"] == incident_id:
            return self.incident
        return None


class FakeRiskRepository:
    def __init__(self, assessment):
        self.assessment = assessment

    def get_assessment(self, assessment_id):
        if self.assessment and self.assessment["assessment_id"] == assessment_id:
            return self.assessment
        return None


def make_incident():
    return {
        "incident_id": "INC-001",
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "description": "Cargo movement was interrupted.",
        "event_country": "IN",
        "event_location": "Mumbai",
        "operational_impact": "CARGO_MOVEMENT_INTERRUPTED",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "affected_entities": [{"entity_name": "Mumbai Port"}],
        "commodities": [{"commodity_name": "Industrial Steel"}],
        "source_articles": [{"article_id": 42}],
        "evidence": [{"evidence_text": "Port operations were suspended."}],
        "impact_assessments": [{
            "overall_outcome": "SUPPLY_CHAIN_IMPACT",
            "assessment_status": "ASSESSED",
        }],
    }


def make_assessment():
    return {
        "assessment_id": "ASSESS-001",
        "incident_id": "INC-001",
        "correlation_id": "CORR-001",
        "entity_type": "SUPPLIER",
        "entity_id": "SUP-001",
        "incident_status": "CONFIRMED",
        "correlation_status": "MATCHED",
        "assessment_status": "EVIDENCE_COLLECTED",
        "exposure_level": "HIGH",
        "risk_severity": "HIGH",
        "assessment_version": "RISK-1.0",
        "assessment_reason": "The incident matches an active supplier.",
        "evidence": [{
            "evidence_source": "GDELT",
            "source_reference_id": "INC-001",
            "evidence_type": "INCIDENT_MATCH",
        }],
        "correlation": {
            "matched_attributes": {
                "entity_name": "Global Raw Materials Ltd",
            },
        },
    }


def make_context():
    return AgentDecisionContext(
        incident_id="INC-001",
        assessment_id="ASSESS-001",
        correlation_id="CORR-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
    )


def make_scenario():
    return RecoveryScenario(
        material_name="Industrial Steel",
        requested_quantity=Decimal("150"),
        unit="kg",
        destination_region="India",
        required_by_days=6,
    )


def make_evaluation(scenario):
    mode = DeliveryModeEvaluation(
        mode=DeliveryMode.STANDARD,
        outcome=RecoveryOutcome.FEASIBLE,
        lead_time_days=4,
        summary="The documented supplier policy supports this mode.",
    )
    expedited = mode.model_copy(update={"mode": DeliveryMode.EXPEDITED})
    result = SupplierRecoveryResult(
        supplier_id="SUP-001",
        supplier_name="Global Raw Materials Ltd",
        standard=mode,
        expedited=expedited,
    )
    return RecoveryEvaluationResponse(
        scenario=scenario,
        evidence_coverage=EvidenceCoverage(
            indexed_documents_total=4,
            indexed_documents_scanned=4,
            supplier_documents_identified=3,
            documents_without_chunks=0,
            all_indexed_documents_scanned=True,
        ),
        policy_version="RECOVERY-1.0",
        suppliers_evaluated=1,
        results=[result],
    )


def make_case_service():
    return AgenticDecisionCaseService(
        incident_repository=FakeIncidentRepository(make_incident()),
        risk_repository=FakeRiskRepository(make_assessment()),
    )


def test_resolves_and_merges_gdelt_operational_and_supplier_evidence():
    service = make_case_service()
    resolution = service.resolve(make_context())
    merged = service.merge_evaluation(
        resolution,
        make_evaluation(make_scenario()),
    )

    assert merged.status == "READY_FOR_HUMAN_REVIEW"
    assert merged.source_systems == [
        "GDELT",
        "Operational model",
        "Supplier RAG",
    ]
    assert merged.intelligence_linked is True
    assert merged.operational_assessment_linked is True
    assert merged.supplier_evidence_status == "AVAILABLE"
    assert merged.indexed_documents_scanned == 4
    assert merged.suppliers_evaluated == 1
    assert resolution.context.incident.title == "Port operations suspended"
    assert resolution.context.risk_assessment.assessment_id == "ASSESS-001"


def test_unassessed_severity_remains_a_human_warning_not_a_missing_source():
    assessment = make_assessment()
    assessment["risk_severity"] = "UNASSESSED"
    service = AgenticDecisionCaseService(
        incident_repository=FakeIncidentRepository(make_incident()),
        risk_repository=FakeRiskRepository(assessment),
    )

    resolution = service.resolve(make_context())
    merged = service.merge_evaluation(
        resolution,
        make_evaluation(make_scenario()),
    )

    assert merged.status == "READY_FOR_HUMAN_REVIEW"
    assert merged.supplier_evidence_status == "AVAILABLE"
    assert any("Risk severity is not assigned" in reason for reason in merged.review_reasons)


def test_unlinked_case_cannot_be_approved(tmp_path):
    class FakeEvaluationService:
        def evaluate(self, scenario):
            return make_evaluation(scenario)

    service = AgenticWorkflowService(
        evaluation_service=FakeEvaluationService(),
        repository=AgentRunRepository(tmp_path / "agentic.db"),
        decision_case_service=make_case_service(),
    )
    run = service.start_run(
        AgentRunRequest(
            goal="Prepare an evidence-backed recovery proposal.",
            scenario=make_scenario(),
        )
    )

    assert run.decision_case.status == "UNLINKED"
    with pytest.raises(ValueError, match="combined decision case"):
        service.approve_run(
            run.run_id,
            AgentApprovalRequest(
                decision=AgentApprovalDecision.APPROVE,
                comment="Attempted before upstream evidence was linked.",
            ),
        )


def test_linked_case_is_persisted_on_agent_run(tmp_path):
    class FakeEvaluationService:
        def evaluate(self, scenario):
            return make_evaluation(scenario)

    repository = AgentRunRepository(tmp_path / "agentic.db")
    service = AgenticWorkflowService(
        evaluation_service=FakeEvaluationService(),
        repository=repository,
        decision_case_service=make_case_service(),
    )
    run = service.start_run(
        AgentRunRequest(
            goal="Prepare an evidence-backed recovery proposal.",
            scenario=make_scenario(),
            decision_context=make_context(),
        )
    )
    persisted = repository.get(run.run_id)

    assert persisted is not None
    assert persisted.decision_context.incident_id == "INC-001"
    assert persisted.decision_case.status == "READY_FOR_HUMAN_REVIEW"
