from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.recovery_evaluation import (
    RecoveryEvaluationResponse,
    RecoveryScenario,
)
from app.schemas.recovery_evidence import EvidenceReference


class AgentRunStatus(str, Enum):
    RUNNING = "RUNNING"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class AgentStepKind(str, Enum):
    EVIDENCE_ANALYSIS = "EVIDENCE_ANALYSIS"
    DETERMINISTIC_RECOVERY_EVALUATION = (
        "DETERMINISTIC_RECOVERY_EVALUATION"
    )
    RECOMMENDATION_PREPARATION = "RECOMMENDATION_PREPARATION"
    HUMAN_APPROVAL = "HUMAN_APPROVAL"
    FAILURE = "FAILURE"


class AgentApprovalDecision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class AgentIncidentContext(BaseModel):
    """Verified GDELT incident material carried into a decision case."""

    model_config = ConfigDict(extra="forbid")

    incident_id: str = Field(min_length=1)
    incident_type: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str | None = None
    event_country: str | None = None
    event_location: str | None = None
    operational_impact: str | None = None
    evidence_status: str = Field(min_length=1)
    extraction_method: str = Field(min_length=1)
    extraction_version: str = Field(min_length=1)
    affected_entities: list[str] = Field(default_factory=list)
    commodities: list[str] = Field(default_factory=list)
    source_articles: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    impact_assessments: list[dict[str, Any]] = Field(default_factory=list)


class AgentRiskAssessmentContext(BaseModel):
    """Persisted incident-to-operations assessment material."""

    model_config = ConfigDict(extra="forbid")

    assessment_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    correlation_id: str | None = None
    entity_type: str = Field(min_length=1)
    entity_id: str = Field(min_length=1)
    incident_status: str = Field(min_length=1)
    correlation_status: str = Field(min_length=1)
    assessment_status: str = Field(min_length=1)
    exposure_level: str = Field(min_length=1)
    risk_severity: str = Field(min_length=1)
    assessment_version: str = Field(min_length=1)
    assessment_reason: str = Field(min_length=1)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    correlation: dict[str, Any] | None = None


class AgentDecisionCase(BaseModel):
    """Combined readiness of GDELT, operational, and supplier evidence."""

    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    source_systems: list[str] = Field(default_factory=list)
    intelligence_linked: bool = False
    operational_assessment_linked: bool = False
    supplier_evidence_status: str = Field(min_length=1)
    indexed_documents_scanned: int = Field(ge=0)
    supplier_documents_identified: int = Field(ge=0)
    suppliers_evaluated: int = Field(ge=0)
    review_reasons: list[str] = Field(default_factory=list)
    required_actions: list[str] = Field(default_factory=list)


class AgentDecisionContext(BaseModel):
    """Traceable upstream context carried into a governed Agentic run."""

    model_config = ConfigDict(extra="forbid")

    incident_id: str | None = Field(default=None, min_length=1)
    assessment_id: str | None = Field(default=None, min_length=1)
    correlation_id: str | None = Field(default=None, min_length=1)
    entity_type: str | None = Field(default=None, min_length=1)
    entity_id: str | None = Field(default=None, min_length=1)
    entity_name: str | None = Field(default=None, min_length=1)
    correlation_match_type: str | None = Field(default=None, min_length=1)
    correlation_strength: str | None = Field(default=None, min_length=1)
    correlation_explanation: str | None = Field(default=None, min_length=1)
    correlation_evidence_count: int | None = Field(default=None, ge=0)
    assessment_status: str | None = Field(default=None, min_length=1)
    exposure_level: str | None = Field(default=None, min_length=1)
    risk_severity: str | None = Field(default=None, min_length=1)
    incident: AgentIncidentContext | None = None
    risk_assessment: AgentRiskAssessmentContext | None = None


class AgentRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal: str = Field(min_length=1)
    scenario: RecoveryScenario
    decision_context: AgentDecisionContext | None = None

    @model_validator(mode="after")
    def validate_goal(self):
        if not self.goal.strip():
            raise ValueError("Agent goal cannot be empty.")

        return self

class AgentStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(
        default_factory=lambda: str(uuid4()),
        min_length=1,
    )
    kind: AgentStepKind
    status: AgentRunStatus
    summary: str = Field(min_length=1)
    started_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    completed_at: datetime | None = None
    evidence_references: list[EvidenceReference] = Field(
        default_factory=list
    )


class AgentApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: AgentApprovalDecision
    comment: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_comment(self):
        if not self.comment.strip():
            raise ValueError("Approval comment cannot be empty.")

        return self


class AgentRunResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(
        default_factory=lambda: str(uuid4()),
        min_length=1,
    )
    goal: str = Field(min_length=1)
    scenario: RecoveryScenario
    decision_context: AgentDecisionContext | None = None
    status: AgentRunStatus
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    steps: list[AgentStep] = Field(default_factory=list)
    recovery_evaluation: RecoveryEvaluationResponse | None = None
    decision_case: AgentDecisionCase | None = None
    recommendations: list[str] = Field(default_factory=list)
    approval_required: bool = True
    approval: AgentApproval | None = None

    @model_validator(mode="after")
    def validate_run(self):
        if not self.goal.strip():
            raise ValueError("Agent goal cannot be empty.")

        if self.status == AgentRunStatus.WAITING_FOR_APPROVAL:
            if not self.approval_required:
                raise ValueError(
                    "Waiting agent runs must require approval."
                )

            if self.approval is not None:
                raise ValueError(
                    "Waiting agent runs cannot already have approval."
                )

        if self.status in {
            AgentRunStatus.COMPLETED,
            AgentRunStatus.CANCELLED,
        } and self.approval is None:
            raise ValueError(
                "Completed or cancelled agent runs require an approval record."
            )

        return self


class AgentApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: AgentApprovalDecision
    comment: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_comment(self):
        if not self.comment.strip():
            raise ValueError("Approval comment cannot be empty.")

        return self


class AgentRunDeleteResponse(BaseModel):
    """Confirmation returned after an admin removes one trace row."""

    deleted: bool = True
    run_id: str = Field(min_length=1)
