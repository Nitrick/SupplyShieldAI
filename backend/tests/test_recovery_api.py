import json

from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OPERATIONAL_DATA = (
    PROJECT_ROOT / "data" / "interim" / "operational-sample.json"
)


def test_get_recovery_strategies():
    response = client.get("/api/recovery/strategies")

    assert response.status_code == 200

    data = response.json()

    assert data["scenarioId"] == "SCN-004"
    assert data["strategyCount"] == 4
    assert len(data["strategies"]) == 4


def test_simulate_recovery():
    response = client.post(
        "/api/recovery/simulate",
        json={"scenario_id": "SCN-004"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["scenario"]["scenarioId"] == "SCN-004"
    assert data["dataClassification"] == (
        "synthetic_simulation_assumptions"
    )
    assert data["strategiesEvaluated"] == 4
    assert len(data["results"]) == 4
    assert len(data["ranking"]) == 4


def test_simulation_does_not_modify_operational_dataset():
    with OPERATIONAL_DATA.open("r", encoding="utf-8") as file:
        original_data = json.load(file)

    response = client.post(
        "/api/recovery/simulate",
        json={"scenario_id": "SCN-004"},
    )

    assert response.status_code == 200

    with OPERATIONAL_DATA.open("r", encoding="utf-8") as file:
        current_data = json.load(file)

    assert current_data == original_data


def test_unsupported_scenario_is_rejected():
    response = client.post(
        "/api/recovery/simulate",
        json={"scenario_id": "SCN-999"},
    )

    assert response.status_code == 422


def test_simulation_requires_scenario_id():
    response = client.post(
        "/api/recovery/simulate",
        json={},
    )

    # The schema supplies SCN-004 as its default.
    assert response.status_code == 422