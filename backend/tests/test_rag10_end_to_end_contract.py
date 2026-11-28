from fastapi.testclient import TestClient

from app.api.dependencies.rag import get_recovery_evaluation_service
from app.main import app
from app.services.recovery.evidence_service import EvidenceService
from app.services.recovery.evaluation_service import (
    RecoveryEvaluationService,
)


class FakeIndexedDocumentRepository:
    def list_indexed_documents_with_chunks(self):
        return [
            {
                "document_id": "e2e-supplier-001",
                "filename": "e2e-supplier-policy.txt",
                "index_status": "INDEXED",
                "chunks": [
                    {
                        "document_id": "e2e-supplier-001",
                        "chunk_id": "e2e-chunk-001",
                        "filename": "e2e-supplier-policy.txt",
                        "chunk_index": 0,
                        "page_number": 1,
                        "content": (
                            "Supplier: E2E Components\n"
                            "Material: Industrial Steel\n"
                            "Standard Lead Time: 5 days\n"
                            "Expedited Lead Time: 2 days\n"
                            "Minimum Order Quantity: 100 kg\n"
                            "Expedited Order Availability: Available\n"
                            "Delivery Region: India"
                        ),
                        "distance": None,
                        "similarity": None,
                    }
                ],
            }
        ]


def test_recovery_api_runs_complete_evidence_to_outcome_contract():
    evaluation_service = RecoveryEvaluationService(
        evidence_service=EvidenceService(
            document_repository=FakeIndexedDocumentRepository()
        )
    )
    app.dependency_overrides[
        get_recovery_evaluation_service
    ] = lambda: evaluation_service

    try:
        response = TestClient(app).post(
            "/api/recovery/evaluate",
            json={
                "material_name": "Industrial Steel",
                "requested_quantity": 150,
                "unit": "kg",
                "destination_region": "India",
                "required_by_days": 6,
            },
        )
    finally:
        app.dependency_overrides.pop(
            get_recovery_evaluation_service,
            None,
        )

    assert response.status_code == 200

    data = response.json()

    assert data["suppliers_evaluated"] == 1
    assert data["evidence_coverage"]["indexed_documents_scanned"] == 1
    assert data["results"][0]["supplier_id"] == "e2e-supplier-001"
    assert data["results"][0]["standard"]["outcome"] == "FEASIBLE"
    assert data["results"][0]["expedited"]["outcome"] == "FEASIBLE"

    reference = data["results"][0]["standard"]["constraints"][0][
        "references"
    ][0]

    assert reference["document_id"] == "e2e-supplier-001"
    assert reference["chunk_id"] == "e2e-chunk-001"
    assert reference["filename"] == "e2e-supplier-policy.txt"
