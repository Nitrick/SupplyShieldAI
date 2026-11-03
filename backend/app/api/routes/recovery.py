from fastapi import APIRouter, HTTPException

from app.schemas.recovery import RecoverySimulationRequest
from app.services.recovery.recovery_service import RecoveryService


router = APIRouter(
    prefix="/recovery",
    tags=["Recovery Management"],
)

recovery_service = RecoveryService()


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