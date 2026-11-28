from fastapi import APIRouter, HTTPException

from app.services.risk.risk_service import RiskService


router = APIRouter(prefix="/risks", tags=["Risk Management"])

risk_service = RiskService()


@router.get("")
def get_risks():
    return risk_service.get_risks()


@router.get("/{risk_id}")
def get_risk(risk_id: str):
    risk = risk_service.get_risk_by_id(risk_id)

    if risk is None:
        raise HTTPException(
            status_code=404,
            detail=f"Risk '{risk_id}' was not found.",
        )

    return risk