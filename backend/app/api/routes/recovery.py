
from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies.rag import (
    get_recovery_evaluation_service,
)

from app.schemas.recovery import RecoverySimulationRequest
from app.schemas.recovery_evaluation import (
    RecoveryEvaluationResponse,
    RecoveryScenario,
)

from app.services.recovery.evaluation_service import (
    RecoveryEvaluationService,
)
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
# Evidence-driven recovery evaluation endpoint
# ---------------------------------------------------------

@router.post(
    "/evaluate",
    response_model=RecoveryEvaluationResponse,
)
def evaluate_recovery(
    request: RecoveryScenario,
    recovery_evaluation_service: RecoveryEvaluationService = Depends(
        get_recovery_evaluation_service
    ),
):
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
