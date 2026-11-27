from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.repositories.gdelt.incident_repository import (
    GdeltIncidentRepository,
)
from app.repositories.incident_correlation_repository import (
    IncidentCorrelationRepository,
)
from app.services.incident_risk_orchestration_service import (
    IncidentRiskOrchestrationService,
)


router = APIRouter(
    prefix="/incident-risks",
    tags=["Incident Risk Assessment"],
)


class RunIncidentRiskAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_size: int = Field(default=100, ge=1, le=500)
    max_incidents: int | None = Field(default=None, ge=0)
    as_of: datetime | None = None
    max_inventory_age_days: int | None = Field(default=None, ge=0)


# Initialize the parent incident repository first because the
# correlation repository has a foreign key to supply_chain_incidents.
incident_repository = GdeltIncidentRepository(
    settings.gdelt_database_path
)

correlation_repository = IncidentCorrelationRepository(
    settings.gdelt_database_path
)

orchestration_service = IncidentRiskOrchestrationService(
    incident_repository=incident_repository,
    correlation_repository=correlation_repository,
)


@router.post("/assessments/run")
def run_incident_risk_assessments(
    request: RunIncidentRiskAssessmentRequest,
) -> dict[str, Any]:
    """
    Correlate persisted incidents with operational entities and
    persist operational evidence assessments.

    This endpoint does not ingest GDELT data, fetch articles,
    or run incident extraction.
    """
    try:
        return orchestration_service.run(**request.model_dump())

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Incident risk assessment failed.",
        ) from exc


@router.get("/assessments")
def get_incident_risk_assessments(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    incident_id: str | None = Query(default=None, min_length=1),
    entity_type: str | None = Query(default=None),
    entity_id: str | None = Query(default=None, min_length=1),
    risk_severity: str | None = Query(default=None),
    assessment_status: str | None = Query(default=None),
) -> dict[str, Any]:
    """
    Return persisted incident-driven assessments.

    total_returned describes the current page, not the total
    number of matching records in the database.
    """
    try:
        assessments = correlation_repository.list_assessments(
            incident_id=incident_id,
            entity_type=entity_type,
            entity_id=entity_id,
            risk_severity=risk_severity,
            assessment_status=assessment_status,
            limit=limit,
            offset=offset,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        "total_returned": len(assessments),
        "limit": limit,
        "offset": offset,
        "filters": {
            "incident_id": incident_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "risk_severity": risk_severity,
            "assessment_status": assessment_status,
        },
        "assessments": assessments,
    }


@router.get("/assessments/{assessment_id}")
def get_incident_risk_assessment(
    assessment_id: str,
) -> dict[str, Any]:
    assessment = correlation_repository.get_assessment(
        assessment_id
    )

    if assessment is None:
        raise HTTPException(
            status_code=404,
            detail="Incident risk assessment not found.",
        )

    return assessment


@router.get("/summary")
def get_incident_risk_summary() -> dict[str, Any]:
    return correlation_repository.get_summary()

