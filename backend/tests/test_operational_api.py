from fastapi.testclient import TestClient

from app.api.routes import operations as operations_route
from app.main import app


client = TestClient(app)


def test_operational_summary_exposes_freshness_and_quality():
    response = client.get("/api/operations/summary")

    assert response.status_code == 200
    data = response.json()

    assert data["source"]["mode"] == "LOCAL_SAMPLE"
    assert data["source"]["freshness_status"] == "STALE"
    assert data["validation"]["status"] == "VALID_WITH_WARNINGS"
    assert data["inventory"]["low_stock_positions"] == 1


def test_operational_inventory_supports_low_stock_filter():
    response = client.get(
        "/api/operations/inventory",
        params={"low_stock_only": "true"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["inventory"][0]["lowStock"] is True


def test_operational_supplier_status_filter():
    response = client.get(
        "/api/operations/suppliers",
        params={"status": "active"},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
