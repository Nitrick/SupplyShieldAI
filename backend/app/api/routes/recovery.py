
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.core.config import PROJECT_ROOT
from app.repositories.rag.document_repository import DocumentRepository
from app.schemas.recovery import RecoverySimulationRequest
from app.schemas.recovery_evaluation import (
    RecoveryEvaluationResponse,
    RecoveryScenario,
)
from app.services.rag.retrieval_service import RetrievalService
from app.services.recovery.evaluation_service import (
    RecoveryEvaluationService,
)
from app.services.recovery.evidence_service import EvidenceService
from app.services.recovery.recovery_service import RecoveryService


router = APIRouter(
    prefix="/recovery",
    tags=["Recovery Management"],
)


# ---------------------------------------------------------
# Existing synthetic recovery simulator
# ---------------------------------------------------------

recovery_service = RecoveryService()


# ---------------------------------------------------------
# RAG infrastructure for evidence-driven recovery evaluation
# ---------------------------------------------------------

RAG_STORAGE = PROJECT_ROOT / "data" / "rag"

document_repository = DocumentRepository(
    RAG_STORAGE / "database" / "documents.db"
)

retrieval_service = RetrievalService(
    document_repository=document_repository,
)

evidence_service = EvidenceService(
    document_repository=document_repository,
)

recovery_evaluation_service = RecoveryEvaluationService(
    evidence_service=evidence_service,
)


# ---------------------------------------------------------
# Existing endpoints - behavior preserved
# ---------------------------------------------------------

@router.get("/strategies")
def get_recovery_strategies():
    return recovery_service.get_strategies()


@router.post("/simulate")
def simulate_recovery(request: RecoverySimulationRequest):
    try:
        return recovery_service.simulate(request.scenario_id)

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# New evidence-driven recovery evaluation endpoint
# ---------------------------------------------------------

@router.post(
    "/evaluate",
    response_model=RecoveryEvaluationResponse,
)
def evaluate_recovery(request: RecoveryScenario):
    try:
        return recovery_evaluation_service.evaluate(request)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Recovery evaluation service is temporarily unavailable.",
        ) from exc
