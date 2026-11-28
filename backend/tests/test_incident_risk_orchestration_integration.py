import json
import sqlite3
from datetime import datetime, timezone

import pytest

from app.repositories.gdelt.incident_repository import (
    GdeltIncidentRepository,
)
from app.repositories.incident_correlation_repository import (
    IncidentCorrelationRepository,
)
from app.services.incident_risk_orchestration_service import (
    IncidentRiskOrchestrationService,
)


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


def _insert_incident(
    database_path,
    incident_id,
    *,
    affected_entities=None,
    commodities=None,
    event_country="India",
    evidence_status="CONFIRMED",
):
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
                "Integration test incident",
                event_country,
                None,
                None,
                None,
                json.dumps(affected_entities or []),
                json.dumps(commodities or []),
                "Potential supplier and inventory impact",
                evidence_status,
                "INTEGRATION_TEST",
                "TEST-1.0",
                now,
                now,
            ),
        )


def _build_integration(tmp_path, incidents):
    database_path = tmp_path / "phase5c_integration.sqlite3"

    # Initialize the parent GDELT tables before correlation tables.
    incident_repository = GdeltIncidentRepository(database_path)
    correlation_repository = IncidentCorrelationRepository(database_path)

    for item in incidents:
        _insert_incident(
            database_path,
            item["incident_id"],
            affected_entities=item.get("affected_entities"),
            commodities=item.get("commodities"),
            event_country=item.get("event_country", "India"),
            evidence_status=item.get("evidence_status", "CONFIRMED"),
        )

    loader_calls = []

    def load_operational_data():
        loader_calls.append(True)
        return _operational_data()

    service = IncidentRiskOrchestrationService(
        incident_repository=incident_repository,
        correlation_repository=correlation_repository,
        operational_data_loader=load_operational_data,
    )

    return (
        service,
        incident_repository,
        correlation_repository,
        database_path,
        loader_calls,
    )


def _table_counts(database_path):
    with sqlite3.connect(database_path) as connection:
        return {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in (
                "supply_chain_incidents",
                "incident_entity_correlations",
                "operational_risk_assessments",
                "risk_assessment_evidence",
            )
        }


def test_real_repositories_persist_exact_match_and_operational_evidence(
    tmp_path,
):
    service, incident_repo, correlation_repo, database_path, loader_calls = (
        _build_integration(
            tmp_path,
            [
                {
                    "incident_id": "INC-INT-001",
                    "affected_entities": [
                        {
                            "type": "SUPPLIER",
                            "name": "Acme Steel Ltd",
                        }
                    ],
                }
            ],
        )
    )

    # Verify the real GDELT repository returns the inserted incident.
    page = incident_repo.get_incidents(limit=10, offset=0)

    assert page["total"] == 1
    assert page["incidents"][0]["incident_id"] == "INC-INT-001"

    result = service.run()

    assert result["incidents_scanned"] == 1
    assert result["incidents_with_candidates"] == 1
    assert result["candidate_count"] == 1
    assert result["assessments_saved"] == 1
    assert result["matched_entities"] == 1
    assert result["review_required_assessments"] == 0
    assert len(loader_calls) == 1

    assessment_result = result["results"][0]["assessments"][0]

    assert assessment_result["correlation_status"] == "MATCHED"
    assert assessment_result["assessment_status"] == "EVIDENCE_COLLECTED"
    assert assessment_result["exposure_level"] == "UNASSESSED"
    assert assessment_result["risk_severity"] == "UNASSESSED"

    counts = _table_counts(database_path)

    assert counts["supply_chain_incidents"] == 1
    assert counts["incident_entity_correlations"] == 1
    assert counts["operational_risk_assessments"] == 1
    assert counts["risk_assessment_evidence"] >= 1

    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row

        assessment = connection.execute(
            """
            SELECT *
            FROM operational_risk_assessments
            WHERE incident_id = ?
            """,
            ("INC-INT-001",),
        ).fetchone()

        evidence = connection.execute(
            """
            SELECT *
            FROM risk_assessment_evidence
            WHERE assessment_id = ?
            """,
            (assessment["assessment_id"],),
        ).fetchall()

        assert assessment["correlation_id"] is not None
        assert assessment["assessment_status"] == "EVIDENCE_COLLECTED"
        assert assessment["exposure_level"] == "UNASSESSED"
        assert assessment["risk_severity"] == "UNASSESSED"
        assert len(evidence) >= 1

        evidence_sources = {row["evidence_source"] for row in evidence}
        assert "INVENTORY" in evidence_sources
        assert "SUPPLIER" in evidence_sources

    assert database_path.exists()
    assert database_path.parent == tmp_path


def test_contextual_country_match_is_persisted_for_human_review(tmp_path):
    (
        service,
        _,
        _,
        database_path,
        _,
    ) = _build_integration(
        tmp_path,
        [
            {
                "incident_id": "INC-INT-002",
                "affected_entities": [],
                "event_country": "India",
            }
        ],
    )

    result = service.run()

    assert result["candidate_count"] >= 1
    assert result["review_required_entities"] >= 1
    assert result["review_required_assessments"] >= 1

    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row

        correlation = connection.execute(
            """
            SELECT *
            FROM incident_entity_correlations
            WHERE incident_id = ?
            """,
            ("INC-INT-002",),
        ).fetchone()

        assessment = connection.execute(
            """
            SELECT *
            FROM operational_risk_assessments
            WHERE incident_id = ?
            """,
            ("INC-INT-002",),
        ).fetchone()

        assert correlation is not None
        assert correlation["match_type"] == "SUPPLIER_COUNTRY"
        assert assessment is not None
        assert assessment["correlation_status"] == "REVIEW_REQUIRED"
        assert assessment["assessment_status"] == "REVIEW_REQUIRED"
        assert assessment["risk_severity"] == "UNASSESSED"


def test_repeated_runs_are_idempotent_for_correlations_assessments_and_evidence(
    tmp_path,
):
    service, _, _, database_path, _ = _build_integration(
        tmp_path,
        [
            {
                "incident_id": "INC-INT-003",
                "affected_entities": [
                    {
                        "type": "SUPPLIER",
                        "name": "Acme Steel Ltd",
                    }
                ],
            }
        ],
    )

    first_result = service.run()
    first_counts = _table_counts(database_path)

    second_result = service.run()
    second_counts = _table_counts(database_path)

    assert first_result["assessments_saved"] == 1
    assert second_result["assessments_saved"] == 1

    assert first_result["results"][0]["assessments"][0]["correlation_id"] == (
        second_result["results"][0]["assessments"][0]["correlation_id"]
    )

    assert first_result["results"][0]["assessments"][0]["assessment_id"] == (
        second_result["results"][0]["assessments"][0]["assessment_id"]
    )

    assert first_counts == second_counts
    assert first_counts["incident_entity_correlations"] == 1
    assert first_counts["operational_risk_assessments"] == 1
    assert first_counts["risk_assessment_evidence"] >= 1


def test_empty_real_incident_repository_does_not_load_operational_data(
    tmp_path,
):
    service, _, _, database_path, loader_calls = _build_integration(
        tmp_path,
        [],
    )

    result = service.run()

    assert result["status"] == "COMPLETED"
    assert result["incidents_available"] == 0
    assert result["incidents_scanned"] == 0
    assert result["assessments_saved"] == 0
    assert result["results"] == []
    assert loader_calls == []

    counts = _table_counts(database_path)

    assert counts["supply_chain_incidents"] == 0
    assert counts["incident_entity_correlations"] == 0
    assert counts["operational_risk_assessments"] == 0
    assert counts["risk_assessment_evidence"] == 0
