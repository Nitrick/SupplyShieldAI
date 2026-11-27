import copy
import json
from pathlib import Path

from app.services.operational import operational_data_service as module
from app.services.operational.operational_data_service import (
    OperationalDataService,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_PATH = PROJECT_ROOT / "data" / "interim" / "operational-sample.json"


def sample_data():
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_snapshot_reports_counts_validation_and_staleness(monkeypatch):
    monkeypatch.setattr(module, "load_operational_data", sample_data)

    snapshot = OperationalDataService().snapshot()

    assert snapshot["source"]["mode"] == "LOCAL_SAMPLE"
    assert snapshot["source"]["freshness_status"] == "STALE"
    assert snapshot["source"]["age_days"] > 0
    assert snapshot["validation"]["status"] == "VALID_WITH_WARNINGS"
    assert snapshot["counts"]["suppliers"] == 2
    assert snapshot["counts"]["products"] == 2
    assert snapshot["inventory"]["positions"] == 2
    assert snapshot["shipments"]["delayed"] == 1
    assert snapshot["risk"]["open"] == 1


def test_inventory_derives_available_quantity_and_low_stock(monkeypatch):
    monkeypatch.setattr(module, "load_operational_data", sample_data)

    inventory = OperationalDataService().inventory(low_stock_only=True)

    assert len(inventory) == 1
    assert inventory[0]["locationId"] == "LOC-002"
    assert inventory[0]["availableQuantity"] == 15
    assert inventory[0]["lowStock"] is True


def test_validation_rejects_unknown_references(monkeypatch):
    data = sample_data()
    data["supplierProducts"].append({
        "supplierProductId": "SP-BAD",
        "supplierId": "SUP-DOES-NOT-EXIST",
        "productId": "RM-001",
    })
    monkeypatch.setattr(module, "load_operational_data", lambda: copy.deepcopy(data))

    validation = OperationalDataService().validate(data)

    assert validation["status"] == "INVALID"
    assert any(
        issue["code"] == "UNKNOWN_SUPPLIER"
        for issue in validation["errors"]
    )
