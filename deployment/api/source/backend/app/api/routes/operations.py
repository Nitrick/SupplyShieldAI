from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.dependencies import get_current_user_when_enforced
from app.services.operational.operational_data_service import OperationalDataService


router = APIRouter(prefix="/operations", tags=["Operational Supply Chain"])
operational_service = OperationalDataService()


@router.get("/summary")
def get_operational_summary(
    refresh: bool = Query(default=False),
    _user: dict | None = Depends(get_current_user_when_enforced),
) -> dict[str, Any]:
    try:
        return operational_service.snapshot(refresh=refresh)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/refresh")
def refresh_operational_data(
    _user: dict | None = Depends(get_current_user_when_enforced),
) -> dict[str, Any]:
    return get_operational_summary(refresh=True, _user=_user)


@router.get("/suppliers")
def get_operational_suppliers(
    status: str | None = Query(default=None),
    _user: dict | None = Depends(get_current_user_when_enforced),
) -> dict[str, Any]:
    suppliers = operational_service.suppliers(status=status)
    return {"total": len(suppliers), "suppliers": suppliers}


@router.get("/inventory")
def get_operational_inventory(
    product_id: str | None = Query(default=None),
    location_id: str | None = Query(default=None),
    low_stock_only: bool = Query(default=False),
    _user: dict | None = Depends(get_current_user_when_enforced),
) -> dict[str, Any]:
    inventory = operational_service.inventory(
        product_id=product_id,
        location_id=location_id,
        low_stock_only=low_stock_only,
    )
    return {"total": len(inventory), "inventory": inventory}


@router.get("/shipments")
def get_operational_shipments(
    status: str | None = Query(default=None),
    _user: dict | None = Depends(get_current_user_when_enforced),
) -> dict[str, Any]:
    shipments = operational_service.shipments(status=status)
    return {"total": len(shipments), "shipments": shipments}


@router.get("/purchase-orders")
def get_operational_purchase_orders(
    status: str | None = Query(default=None),
    _user: dict | None = Depends(get_current_user_when_enforced),
) -> dict[str, Any]:
    orders = operational_service.purchase_orders(status=status)
    return {"total": len(orders), "purchaseOrders": orders}
