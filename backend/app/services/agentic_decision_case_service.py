"""Resolve the sources that must be present for a governed decision case."""

from dataclasses import dataclass
from typing import Any

from app.repositories.gdelt.incident_repository import GdeltIncidentRepository
from app.repositories.incident_correlation_repository import (
    IncidentCorrelationRepository,
)
from app.schemas.agentic import (
    AgentDecisionCase,
    AgentDecisionContext,
    AgentIncidentContext,
    AgentRiskAssessmentContext,
)
from app.schemas.recovery_evaluation import RecoveryEvaluationResponse


@dataclass(frozen=True)
class ResolvedAgentContext:
    context: AgentDecisionContext | None
    decision_case: AgentDecisionCase


class AgenticDecisionCaseService:
    """Join verified GDELT/risk records with the supplier RAG evaluation.

    This service only reads persisted records. It does not assign a risk
    score, infer missing operational facts, or execute a recovery action.
    """

    def __init__(
        self,
        *,
        incident_repository: GdeltIncidentRepository,
        risk_repository: IncidentCorrelationRepository,
    ):
        self.incident_repository = incident_repository
        self.risk_repository = risk_repository

    @staticmethod
    def _string_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value if item is not None]

    @classmethod
    def _incident_context(cls, incident: dict[str, Any]) -> AgentIncidentContext:
        return AgentIncidentContext(
            incident_id=str(incident["incident_id"]),
            incident_type=str(incident["incident_type"]),
            title=str(incident["title"]),
            description=incident.get("description"),
            event_country=incident.get("event_country"),
            event_location=incident.get("event_location"),
            operational_impact=incident.get("operational_impact"),
            evidence_status=str(incident["evidence_status"]),
            extraction_method=str(incident["extraction_method"]),
            extraction_version=str(incident["extraction_version"]),
            affected_entities=cls._string_list(incident.get("affected_entities")),
            commodities=cls._string_list(incident.get("commodities")),
            source_articles=list(incident.get("source_articles") or []),
            evidence=list(incident.get("evidence") or []),
            impact_assessments=list(incident.get("impact_assessments") or []),
        )

    @staticmethod
    def _risk_context(assessment: dict[str, Any]) -> AgentRiskAssessmentContext:
        return AgentRiskAssessmentContext(
            assessment_id=str(assessment["assessment_id"]),
            incident_id=str(assessment["incident_id"]),
            correlation_id=(
                str(assessment["correlation_id"])
                if assessment.get("correlation_id")
                else None
            ),
            entity_type=str(assessment["entity_type"]),
            entity_id=str(assessment["entity_id"]),
            incident_status=str(assessment["incident_status"]),
            correlation_status=str(assessment["correlation_status"]),
            assessment_status=str(assessment["assessment_status"]),
            exposure_level=str(assessment["exposure_level"]),
            risk_severity=str(assessment["risk_severity"]),
            assessment_version=str(assessment["assessment_version"]),
            assessment_reason=str(assessment["assessment_reason"]),
            evidence=list(assessment.get("evidence") or []),
            correlation=assessment.get("correlation"),
        )

    @staticmethod
    def _append_unique(items: list[str], values: list[str]) -> None:
        for value in values:
            if value and value not in items:
                items.append(value)

    def resolve(
        self,
        context: AgentDecisionContext | None,
    ) -> ResolvedAgentContext:
        """Resolve and validate the persisted upstream records in context."""
        if context is None:
            return ResolvedAgentContext(
                context=None,
                decision_case=AgentDecisionCase(
                    status="UNLINKED",
                    summary=(
                        "This proposal is not linked to a validated GDELT "
                        "incident or operational risk assessment."
                    ),
                    source_systems=["Supplier RAG"],
                    supplier_evidence_status="PENDING",
                    indexed_documents_scanned=0,
                    supplier_documents_identified=0,
                    suppliers_evaluated=0,
                    review_reasons=[
                        "A combined intelligence and operations case was not supplied."
                    ],
                    required_actions=[
                        "Start from a persisted incident in Global Intelligence "
                        "and run Risk Management before approval."
                    ],
                ),
            )

        incident_id = context.incident_id
        assessment: dict[str, Any] | None = None

        if context.assessment_id:
            assessment = self.risk_repository.get_assessment(
                context.assessment_id
            )
            if assessment is None:
                raise ValueError(
                    f"Linked risk assessment {context.assessment_id} was not found."
                )

            assessment_incident_id = str(assessment["incident_id"])
            if incident_id and incident_id != assessment_incident_id:
                raise ValueError(
                    "The incident and risk assessment do not belong to the same case."
                )
            incident_id = assessment_incident_id

            if (
                context.correlation_id
                and context.correlation_id != assessment.get("correlation_id")
            ):
                raise ValueError(
                    "The supplied correlation does not belong to the risk assessment."
                )

            if (
                context.entity_id
                and context.entity_id != str(assessment["entity_id"])
            ):
                raise ValueError(
                    "The supplied entity does not belong to the risk assessment."
                )

        incident: dict[str, Any] | None = None
        if incident_id:
            incident = self.incident_repository.get_incident(incident_id)
            if incident is None:
                raise ValueError(
                    f"Linked GDELT incident {incident_id} was not found."
                )

        updates: dict[str, Any] = {}
        if incident is not None:
            updates["incident"] = self._incident_context(incident)
            updates["incident_id"] = str(incident["incident_id"])

        if assessment is not None:
            updates["risk_assessment"] = self._risk_context(assessment)
            updates["assessment_id"] = str(assessment["assessment_id"])
            updates["incident_id"] = str(assessment["incident_id"])
            updates["correlation_id"] = assessment.get("correlation_id")
            updates["entity_type"] = str(assessment["entity_type"])
            updates["entity_id"] = str(assessment["entity_id"])
            if not context.entity_name:
                matched_attributes = (
                    (assessment.get("correlation") or {})
                    .get("matched_attributes")
                    or {}
                )
                if matched_attributes.get("entity_name"):
                    updates["entity_name"] = str(
                        matched_attributes["entity_name"]
                    )

        resolved_context = context.model_copy(update=updates)
        source_systems = ["Supplier RAG"]
        review_reasons: list[str] = []
        required_actions: list[str] = []
        upstream_case_ready = incident is not None and assessment is not None

        if incident is not None:
            source_systems.insert(0, "GDELT")
        else:
            upstream_case_ready = False
            review_reasons.append(
                "No validated GDELT incident is linked to this proposal."
            )
            required_actions.append(
                "Link a persisted GDELT incident before treating the proposal "
                "as a combined business decision."
            )

        if assessment is not None:
            source_systems.insert(1 if "GDELT" in source_systems else 0, "Operational model")
            correlation_status = str(
                assessment.get("correlation_status", "")
            ).upper()
            assessment_status = str(
                assessment.get("assessment_status", "")
            ).upper()
            if correlation_status != "MATCHED":
                upstream_case_ready = False
                review_reasons.append(
                    f"Operational correlation is {correlation_status or 'UNKNOWN'}."
                )
                required_actions.append(
                    "Review the incident-to-asset match before approving a recovery proposal."
                )
            if assessment_status != "EVIDENCE_COLLECTED":
                upstream_case_ready = False
                review_reasons.append(
                    f"Operational assessment is {assessment_status or 'UNKNOWN'}."
                )
                required_actions.append(
                    "Resolve the operational assessment status before relying on the match."
                )
            if str(assessment.get("risk_severity")) == "UNASSESSED":
                review_reasons.append(
                    "Risk severity is not assigned by the current approved policy."
                )
                required_actions.append(
                    "Human review must confirm the business impact before any "
                    "future action plan is authorized."
                )
        else:
            review_reasons.append(
                "No persisted incident-to-operations assessment is linked."
            )
            required_actions.append(
                "Run Risk Management for the incident and carry its assessment into this case."
            )

        if upstream_case_ready:
            status = "READY_FOR_HUMAN_REVIEW"
            summary = (
                "GDELT intelligence, operational evidence, and supplier-policy "
                "evidence are linked and ready for human review."
            )
        else:
            status = "REVIEW_REQUIRED"
            summary = (
                "The proposal has upstream context, but one or more intelligence "
                "or operational gates still require human review."
            )

        return ResolvedAgentContext(
            context=resolved_context,
            decision_case=AgentDecisionCase(
                status=status,
                summary=summary,
                source_systems=source_systems,
                intelligence_linked=incident is not None,
                operational_assessment_linked=assessment is not None,
                supplier_evidence_status="PENDING",
                indexed_documents_scanned=0,
                supplier_documents_identified=0,
                suppliers_evaluated=0,
                review_reasons=review_reasons,
                required_actions=list(dict.fromkeys(required_actions)),
            ),
        )

    def merge_evaluation(
        self,
        resolution: ResolvedAgentContext,
        evaluation: RecoveryEvaluationResponse,
    ) -> AgentDecisionCase:
        """Add supplier-RAG readiness to the resolved upstream case."""
        case = resolution.decision_case.model_copy(deep=True)
        coverage = evaluation.evidence_coverage
        case.indexed_documents_scanned = (
            coverage.indexed_documents_scanned if coverage else 0
        )
        case.supplier_documents_identified = (
            coverage.supplier_documents_identified if coverage else 0
        )
        case.suppliers_evaluated = evaluation.suppliers_evaluated

        if evaluation.suppliers_evaluated == 0:
            case.supplier_evidence_status = "MISSING"
            case.status = "BLOCKED"
            case.review_reasons.append(
                "No validated supplier evidence produced a recovery evaluation."
            )
            case.required_actions.append(
                "Index valid supplier documents and rerun the recovery evaluation."
            )
        elif coverage and coverage.warnings:
            case.supplier_evidence_status = "WARNINGS"
            self._append_unique(case.review_reasons, coverage.warnings)
            case.required_actions.append(
                "Resolve supplier-document coverage warnings before approval."
            )
            if case.status == "READY_FOR_HUMAN_REVIEW":
                case.status = "REVIEW_REQUIRED"
        else:
            case.supplier_evidence_status = "AVAILABLE"

        case.review_reasons = list(dict.fromkeys(case.review_reasons))
        case.required_actions = list(dict.fromkeys(case.required_actions))

        if case.status == "READY_FOR_HUMAN_REVIEW":
            case.summary = (
                "GDELT intelligence, operational evidence, and indexed supplier "
                "policy evidence are linked and ready for human review."
            )
        elif case.status == "BLOCKED":
            case.summary = (
                "The combined decision case is blocked because required evidence "
                "is missing or unreadable."
            )
        elif not case.intelligence_linked:
            case.summary = (
                "Supplier policy evidence is available, but no validated GDELT "
                "incident is linked to this proposal."
            )
        else:
            case.summary = (
                "The combined case is available, but one or more upstream "
                "conditions still require human review."
            )

        return case
