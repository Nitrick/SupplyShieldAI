from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import incident_risks as incident_risks_route
from app.api.routes import risks as risks_route


client = TestClient(app)


def test_run_assessments_delegates_validated_request(monkeypatch):
    expected = {
        "status": "COMPLETED",
        "incidents_available": 2,
        "incidents_scanned": 2,
        "assessments_saved": 1,
        "results": [],
    }

    class FakeOrchestrationService:
        def run(self, **kwargs):
            assert kwargs["page_size"] == 25
            assert kwargs["max_incidents"] == 10
            assert kwargs["max_inventory_age_days"] == 7
            assert kwargs["as_of"] == datetime(
                2026, 11, 22, 10, 0, tzinfo=timezone.utc
            )
            return expected

    monkeypatch.setattr(
        incident_risks_route,
        "orchestration_service",
        FakeOrchestrationService(),
    )

    response = client.post(
        "/api/incident-risks/assessments/run",
        json={
            "page_size": 25,
            "max_incidents": 10,
            "as_of": "2026-11-22T10:00:00Z",
            "max_inventory_age_days": 7,
        },
    )

    assert response.status_code == 200
    assert response.json() == expected


def test_run_assessments_uses_safe_defaults(monkeypatch):
    class FakeOrchestrationService:
        def run(self, **kwargs):
            assert kwargs == {
                "page_size": 100,
                "max_incidents": None,
                "as_of": None,
                "max_inventory_age_days": None,
            }
            return {"status": "COMPLETED"}

    monkeypatch.setattr(
        incident_risks_route,
        "orchestration_service",
        FakeOrchestrationService(),
    )

    response = client.post(
        "/api/incident-risks/assessments/run",
        json={},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "COMPLETED"


def test_run_assessments_rejects_invalid_request():
    response = client.post(
        "/api/incident-risks/assessments/run",
        json={
            "page_size": 0,
            "max_incidents": -1,
        },
    )

    assert response.status_code == 422


def test_run_assessments_rejects_unknown_fields():
    response = client.post(
        "/api/incident-risks/assessments/run",
        json={"unexpected": True},
    )

    assert response.status_code == 422


def test_run_assessments_maps_value_error_to_400(monkeypatch):
    class FakeOrchestrationService:
        def run(self, **kwargs):
            raise ValueError("Invalid assessment request.")

    monkeypatch.setattr(
        incident_risks_route,
        "orchestration_service",
        FakeOrchestrationService(),
    )

    response = client.post(
        "/api/incident-risks/assessments/run",
        json={},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid assessment request."


def test_list_assessments_returns_repository_results(monkeypatch):
    expected = [
        {
            "assessment_id": "assessment-1",
            "incident_id": "incident-1",
            "entity_type": "SUPPLIER",
            "entity_id": "SUP-001",
            "risk_severity": "UNASSESSED",
        }
    ]

    class FakeCorrelationRepository:
        def list_assessments(self, **kwargs):
            assert kwargs == {
                "incident_id": "incident-1",
                "entity_type": "SUPPLIER",
                "entity_id": "SUP-001",
                "risk_severity": "UNASSESSED",
                "assessment_status": "REVIEW_REQUIRED",
                "limit": 10,
                "offset": 5,
            }
            return expected

    monkeypatch.setattr(
        incident_risks_route,
        "correlation_repository",
        FakeCorrelationRepository(),
    )

    response = client.get(
        "/api/incident-risks/assessments"
        "?incident_id=incident-1"
        "&entity_type=SUPPLIER"
        "&entity_id=SUP-001"
        "&risk_severity=UNASSESSED&assessment_status=REVIEW_REQUIRED"
        "&limit=10&offset=5"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_returned"] == 1
    assert data["assessments"] == expected
    assert data["filters"]["entity_type"] == "SUPPLIER"


def test_list_assessments_rejects_invalid_repository_filter(monkeypatch):
    class FakeCorrelationRepository:
        def list_assessments(self, **kwargs):
            raise ValueError("Invalid entity_type.")

    monkeypatch.setattr(
        incident_risks_route,
        "correlation_repository",
        FakeCorrelationRepository(),
    )

    response = client.get(
        "/api/incident-risks/assessments?entity_type=UNKNOWN"
    )

    assert response.status_code == 400


def test_list_assessments_validates_pagination():
    response = client.get(
        "/api/incident-risks/assessments?limit=0"
    )

    assert response.status_code == 422


def test_get_assessment_includes_repository_evidence(monkeypatch):
    expected = {
        "assessment_id": "assessment-1",
        "incident_id": "incident-1",
        "evidence": [
            {
                "evidence_source": "INVENTORY",
                "source_reference_id": "INV-001",
            }
        ],
    }

    class FakeCorrelationRepository:
        def get_assessment(self, assessment_id):
            assert assessment_id == "assessment-1"
            return expected

    monkeypatch.setattr(
        incident_risks_route,
        "correlation_repository",
        FakeCorrelationRepository(),
    )

    response = client.get(
        "/api/incident-risks/assessments/assessment-1"
    )

    assert response.status_code == 200
    assert response.json() == expected
    assert response.json()["evidence"][0]["evidence_source"] == "INVENTORY"


def test_get_assessment_returns_404_when_missing(monkeypatch):
    class FakeCorrelationRepository:
        def get_assessment(self, assessment_id):
            return None

    monkeypatch.setattr(
        incident_risks_route,
        "correlation_repository",
        FakeCorrelationRepository(),
    )

    response = client.get(
        "/api/incident-risks/assessments/missing"
    )

    assert response.status_code == 404


def test_get_summary_returns_repository_counts(monkeypatch):
    expected = {
        "correlation_count": 3,
        "assessment_count": 2,
        "evidence_count": 5,
    }

    class FakeCorrelationRepository:
        def get_summary(self):
            return expected

    monkeypatch.setattr(
        incident_risks_route,
        "correlation_repository",
        FakeCorrelationRepository(),
    )

    response = client.get("/api/incident-risks/summary")

    assert response.status_code == 200
    assert response.json() == expected


def test_existing_risks_endpoint_remains_unchanged(monkeypatch):
    expected = {
        "assessmentCount": 1,
        "riskCount": 1,
        "risks": [{"riskEventId": "RISK-001"}],
    }

    class FakeRiskService:
        def get_risks(self):
            return expected

    monkeypatch.setattr(
        risks_route,
        "risk_service",
        FakeRiskService(),
    )

    response = client.get("/api/risks")

    assert response.status_code == 200
    assert response.json() == expected

