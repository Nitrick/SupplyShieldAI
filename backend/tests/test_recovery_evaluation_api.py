
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies.rag import (
    get_recovery_evaluation_service,
)
from app.schemas.recovery_evaluation import (
    EvidenceCoverage,
    InvalidSupplierDocument,
    RecoveryEvaluationResponse,
)


client = TestClient(app)


def override_evaluation_service(monkeypatch, service):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_recovery_evaluation_service,
        lambda: service,
    )


def valid_request():
    return {
        "material_name": "Industrial Steel",
        "requested_quantity": 150,
        "unit": "kg",
        "destination_region": "India",
        "required_by_days": 6,
    }


def empty_response(scenario, evidence_coverage=None):
    return RecoveryEvaluationResponse(
        scenario=scenario,
        policy_version="RAG-9.2-v1",
        suppliers_evaluated=0,
        results=[],
        evidence_coverage=evidence_coverage,
    )


def test_evaluate_recovery_returns_valid_response(monkeypatch):
    class FakeEvaluationService:
        def evaluate(self, scenario):
            return empty_response(scenario)

    override_evaluation_service(
        monkeypatch,
        FakeEvaluationService(),
    )

    response = client.post(
        "/api/recovery/evaluate",
        json=valid_request(),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["scenario"]["material_name"] == "Industrial Steel"
    assert data["scenario"]["requested_quantity"] == "150"
    assert data["scenario"]["unit"] == "kg"
    assert data["scenario"]["destination_region"] == "India"
    assert data["scenario"]["required_by_days"] == 6

    assert data["policy_version"] == "RAG-9.2-v1"
    assert data["suppliers_evaluated"] == 0
    assert data["results"] == []
    assert data["evidence_coverage"] is None


def test_evaluate_recovery_rejects_missing_required_fields():
    response = client.post(
        "/api/recovery/evaluate",
        json={
            "material_name": "Industrial Steel",
        },
    )

    assert response.status_code == 422


def test_evaluate_recovery_rejects_invalid_quantity():
    payload = valid_request()
    payload["requested_quantity"] = -10

    response = client.post(
        "/api/recovery/evaluate",
        json=payload,
    )

    assert response.status_code == 422


def test_evaluate_recovery_rejects_zero_quantity():
    payload = valid_request()
    payload["requested_quantity"] = 0

    response = client.post(
        "/api/recovery/evaluate",
        json=payload,
    )

    assert response.status_code == 422


def test_evaluate_recovery_rejects_negative_deadline():
    payload = valid_request()
    payload["required_by_days"] = -1

    response = client.post(
        "/api/recovery/evaluate",
        json=payload,
    )

    assert response.status_code == 422


def test_evaluate_recovery_rejects_unknown_fields():
    payload = valid_request()
    payload["supplier_id"] = "supplier-123"

    response = client.post(
        "/api/recovery/evaluate",
        json=payload,
    )

    assert response.status_code == 422


def test_evaluate_recovery_returns_400_for_value_error(monkeypatch):
    class FakeEvaluationService:
        def evaluate(self, scenario):
            raise ValueError("Invalid recovery evaluation request.")

    override_evaluation_service(
        monkeypatch,
        FakeEvaluationService(),
    )

    response = client.post(
        "/api/recovery/evaluate",
        json=valid_request(),
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Invalid recovery evaluation request."
    )


def test_evaluate_recovery_returns_503_for_runtime_error(monkeypatch):
    class FakeEvaluationService:
        def evaluate(self, scenario):
            raise RuntimeError("Retrieval service unavailable.")

    override_evaluation_service(
        monkeypatch,
        FakeEvaluationService(),
    )

    response = client.post(
        "/api/recovery/evaluate",
        json=valid_request(),
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Recovery evaluation service is temporarily unavailable."
    )


def test_existing_simulation_endpoint_still_works():
    response = client.post(
        "/api/recovery/simulate",
        json={"scenario_id": "SCN-004"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["scenario"]["scenarioId"] == "SCN-004"
    assert data["strategiesEvaluated"] == 4
    assert len(data["results"]) == 4


def test_evaluate_recovery_returns_evidence_coverage(monkeypatch):
    coverage_data = EvidenceCoverage(
        indexed_documents_total=3,
        indexed_documents_scanned=3,
        supplier_documents_identified=3,
        documents_without_chunks=0,
        all_indexed_documents_scanned=True,
        warnings=[],
    )

    class FakeEvaluationService:
        def evaluate(self, scenario):
            return empty_response(
                scenario,
                evidence_coverage=coverage_data,
            )

    override_evaluation_service(
        monkeypatch,
        FakeEvaluationService(),
    )

    response = client.post(
        "/api/recovery/evaluate",
        json=valid_request(),
    )

    assert response.status_code == 200

    coverage = response.json()["evidence_coverage"]

    assert coverage is not None
    assert coverage["indexed_documents_total"] == 3
    assert coverage["indexed_documents_scanned"] == 3
    assert coverage["supplier_documents_identified"] == 3
    assert coverage["documents_without_chunks"] == 0
    assert coverage["all_indexed_documents_scanned"] is True
    assert coverage["warnings"] == []


def test_evaluate_recovery_returns_invalid_supplier_documents(monkeypatch):
    warning = (
        "1 supplier document(s) were identified "
        "but failed evidence validation."
    )

    invalid_document = InvalidSupplierDocument(
        document_id="supplier-policy-invalid-001",
        reason=(
            "effective_to: Effective To cannot be earlier "
            "than Effective From."
        ),
    )

    coverage_data = EvidenceCoverage(
        indexed_documents_total=3,
        indexed_documents_scanned=3,
        supplier_documents_identified=2,
        documents_without_chunks=0,
        all_indexed_documents_scanned=True,
        invalid_supplier_documents=[invalid_document],
        warnings=[warning],
    )

    class FakeEvaluationService:
        def evaluate(self, scenario):
            return empty_response(
                scenario,
                evidence_coverage=coverage_data,
            )

    override_evaluation_service(
        monkeypatch,
        FakeEvaluationService(),
    )

    response = client.post(
        "/api/recovery/evaluate",
        json=valid_request(),
    )

    assert response.status_code == 200

    coverage = response.json()["evidence_coverage"]

    assert coverage is not None
    assert coverage["indexed_documents_total"] == 3
    assert coverage["indexed_documents_scanned"] == 3
    assert coverage["supplier_documents_identified"] == 2
    assert coverage["documents_without_chunks"] == 0
    assert coverage["all_indexed_documents_scanned"] is True

    assert len(coverage["invalid_supplier_documents"]) == 1

    invalid_record = coverage["invalid_supplier_documents"][0]

    assert invalid_record["document_id"] == (
        "supplier-policy-invalid-001"
    )
    assert "effective_to" in invalid_record["reason"]

    assert coverage["warnings"] == [warning]


def test_evaluate_recovery_reports_documents_without_chunks(monkeypatch):
    warning = (
        "One indexed document has no chunks. "
        "Supplier evidence could not be extracted from that document."
    )

    coverage_data = EvidenceCoverage(
        indexed_documents_total=4,
        indexed_documents_scanned=4,
        supplier_documents_identified=3,
        documents_without_chunks=1,
        all_indexed_documents_scanned=True,
        warnings=[warning],
    )

    class FakeEvaluationService:
        def evaluate(self, scenario):
            return empty_response(
                scenario,
                evidence_coverage=coverage_data,
            )

    override_evaluation_service(
        monkeypatch,
        FakeEvaluationService(),
    )

    response = client.post(
        "/api/recovery/evaluate",
        json=valid_request(),
    )

    assert response.status_code == 200

    coverage = response.json()["evidence_coverage"]

    assert coverage is not None
    assert coverage["indexed_documents_total"] == 4
    assert coverage["indexed_documents_scanned"] == 4
    assert coverage["supplier_documents_identified"] == 3
    assert coverage["documents_without_chunks"] == 1
    assert coverage["all_indexed_documents_scanned"] is True
    assert coverage["warnings"] == [warning]
