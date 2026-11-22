import json
import sqlite3
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import incident_risks as incident_risks_route
from app.repositories.gdelt.incident_repository import GdeltIncidentRepository
from app.repositories.incident_correlation_repository import (
    IncidentCorrelationRepository,
)
from app.services.incident_risk_orchestration_service import (
    IncidentRiskOrchestrationService,
)


client = TestClient(app)


def _operational_data():
    return {
        "suppliers": [
            {
                "supplierId": "SUP-001",
                "name": "Acme Steel Ltd",
                "country": "India",
                "status": "active",
            }
        ],
        "products": [
            {
                "productId": "RM-001",
                "name": "Industrial Steel",
                "sku": "STEEL-001",
                "category": "raw_material",
            }
        ],
        "supplierProducts": [
            {
                "supplierProductId": "SP-001",
                "supplierId": "SUP-001",
                "productId": "RM-001",
                "leadTimeDays": 10,
            }
        ],
        "purchaseOrders": [],
        "shipments": [],
        "inventory": [
            {
                "inventoryId": "INV-001",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "onHandQuantity": 100,
                "reservedQuantity": 20,
                "reorderLevel": 30,
                "lastUpdated": "2026-10-30T08:00:00Z",
            }
        ],
        "locations": [],
        "billOfMaterials": [],
        "productionOrders": [],
    }


def _insert_incident(database_path, incident_id):
    now = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO supply_chain_incidents (
                incident_id,
                incident_type,
                title,
                description,
                event_country,
                event_location,
                event_start_date,
                event_end_date,
                affected_entities_json,
                commodities_json,
                operational_impact,
                evidence_status,
                extraction_method,
                extraction_version,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                "SUPPLY_CHAIN_DISRUPTION",
                "Industrial supply disruption",
                "Phase 5E API integration test incident",
                "India",
                None,
                None,
                None,
                json.dumps(
                    [
                        {
                            "type": "SUPPLIER",
                            "name": "Acme Steel Ltd",
                        }
                    ]
                ),
                json.dumps(["Industrial Steel"]),
                "Potential supplier and inventory impact",
                "CONFIRMED",
                "INTEGRATION_TEST",
                "TEST-1.0",
                now,
                now,
            ),
        )


def _build_api(tmp_path, monkeypatch, *, insert_incident):
    database_path = tmp_path / "phase5e_api_integration.sqlite3"

    # Initialize parent tables before correlation tables because of the FK.
    incident_repository = GdeltIncidentRepository(database_path)
    correlation_repository = IncidentCorrelationRepository(database_path)

    if insert_incident:
        _insert_incident(database_path, "INC-API-001")

    loader_calls = []

    def load_operational_data():
        loader_calls.append(True)
        return _operational_data()

    orchestration_service = IncidentRiskOrchestrationService(
        incident_repository=incident_repository,
        correlation_repository=correlation_repository,
        operational_data_loader=load_operational_data,
    )

    # Replace route-level dependencies with isolated test instances.
    monkeypatch.setattr(
        incident_risks_route,
        "incident_repository",
        incident_repository,
    )
    monkeypatch.setattr(
        incident_risks_route,
        "correlation_repository",
        correlation_repository,
    )
    monkeypatch.setattr(
        incident_risks_route,
        "orchestration_service",
        orchestration_service,
    )

    return database_path, loader_calls


def test_real_api_run_list_detail_and_summary_end_to_end(
    tmp_path,
    monkeypatch,
):
    database_path, loader_calls = _build_api(
        tmp_path,
        monkeypatch,
        insert_incident=True,
    )

    # 1. Run assessment through the actual HTTP endpoint.
    run_response = client.post(
        "/api/incident-risks/assessments/run",
        json={},
    )

    assert run_response.status_code == 200
    run_data = run_response.json()

    assert run_data["status"] == "COMPLETED"
    assert run_data["incidents_scanned"] == 1
    assert run_data["candidate_count"] == 1
    assert run_data["assessments_saved"] == 1
    assert len(loader_calls) == 1

    assessment_result = run_data["results"][0]["assessments"][0]

    assert run_data["results"][0]["incident_id"] == "INC-API-001"
    assert assessment_result["correlation_status"] == "MATCHED"
    assert assessment_result["assessment_status"] == "EVIDENCE_COLLECTED"
    assert assessment_result["exposure_level"] == "UNASSESSED"
    assert assessment_result["risk_severity"] == "UNASSESSED"

    assessment_id = assessment_result["assessment_id"]
    assert assessment_id

    # 2. Retrieve persisted assessment through the list endpoint.
    list_response = client.get(
        "/api/incident-risks/assessments",
        params={"incident_id": "INC-API-001"},
    )

    assert list_response.status_code == 200
    list_data = list_response.json()

    assert list_data["total_returned"] == 1
    assert len(list_data["assessments"]) == 1
    assert list_data["assessments"][0]["assessment_id"] == assessment_id

    # 3. Retrieve assessment details and persisted evidence.
    detail_response = client.get(
        f"/api/incident-risks/assessments/{assessment_id}"
    )

    assert detail_response.status_code == 200
    detail_data = detail_response.json()

    assert detail_data["assessment_id"] == assessment_id
    assert detail_data["incident_id"] == "INC-API-001"
    assert len(detail_data["evidence"]) >= 1

    evidence_sources = {
        item["evidence_source"] for item in detail_data["evidence"]
    }
    assert "SUPPLIER" in evidence_sources
    assert "INVENTORY" in evidence_sources

    # 4. Verify summary is based on real persisted records.
    summary_response = client.get("/api/incident-risks/summary")

    assert summary_response.status_code == 200
    summary = summary_response.json()

    assert summary["correlation_count"] == 1
    assert summary["assessment_count"] == 1
    assert summary["evidence_count"] >= 1

    # 5. Verify all writes went to the isolated temporary database.
    assert database_path.exists()
    assert database_path.parent == tmp_path

    with sqlite3.connect(database_path) as connection:
        incident_count = connection.execute(
            "SELECT COUNT(*) FROM supply_chain_incidents"
        ).fetchone()[0]

        correlation_count = connection.execute(
            "SELECT COUNT(*) FROM incident_entity_correlations"
        ).fetchone()[0]

        assessment_count = connection.execute(
            "SELECT COUNT(*) FROM operational_risk_assessments"
        ).fetchone()[0]

        evidence_count = connection.execute(
            "SELECT COUNT(*) FROM risk_assessment_evidence"
        ).fetchone()[0]

    assert incident_count == 1
    assert correlation_count == 1
    assert assessment_count == 1
    assert evidence_count >= 1


def test_empty_database_api_run_does_not_load_operational_data(
    tmp_path,
    monkeypatch,
):
    database_path, loader_calls = _build_api(
        tmp_path,
        monkeypatch,
        insert_incident=False,
    )

    run_response = client.post(
        "/api/incident-risks/assessments/run",
        json={},
    )

    assert run_response.status_code == 200

    run_data = run_response.json()
    assert run_data["status"] == "COMPLETED"
    assert run_data["incidents_available"] == 0
    assert run_data["incidents_scanned"] == 0
    assert run_data["assessments_saved"] == 0
    assert run_data["results"] == []
    assert loader_calls == []

    list_response = client.get("/api/incident-risks/assessments")
    assert list_response.status_code == 200
    assert list_response.json()["total_returned"] == 0

    summary_response = client.get("/api/incident-risks/summary")
    assert summary_response.status_code == 200

    summary = summary_response.json()
    assert summary["correlation_count"] == 0
    assert summary["assessment_count"] == 0
    assert summary["evidence_count"] == 0

    assert database_path.exists()
    assert database_path.parent == tmp_path
