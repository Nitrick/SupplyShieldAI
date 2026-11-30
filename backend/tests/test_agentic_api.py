from decimal import Decimal

from fastapi.testclient import TestClient

from app.api.dependencies.rag import get_agentic_workflow_service
from app.main import app
from app.repositories.agentic_run_repository import AgentRunRepository
from app.schemas.recovery_evaluation import (
    RecoveryEvaluationResponse,
)
from app.services.agentic_workflow_service import AgenticWorkflowService


class FakeEvaluationService:
    def evaluate(self, scenario):
        return RecoveryEvaluationResponse(
            scenario=scenario,
            suppliers_evaluated=0,
            results=[],
        )


def test_agentic_api_exposes_trace_and_human_approval_gate(tmp_path):
    service = AgenticWorkflowService(
        evaluation_service=FakeEvaluationService(),
        repository=AgentRunRepository(tmp_path / "agentic-api.db"),
    )
    app.dependency_overrides[get_agentic_workflow_service] = (
        lambda: service
    )

    try:
        client = TestClient(app)
        response = client.post(
            "/api/agentic/runs",
            json={
                "goal": "Prepare an evidence-backed recovery proposal.",
                "scenario": {
                    "material_name": "Industrial Steel",
                    "requested_quantity": float(Decimal("150")),
                    "unit": "kg",
                    "destination_region": "India",
                    "required_by_days": 6,
                },
            },
        )

        assert response.status_code == 201
        run = response.json()
        assert run["status"] == "WAITING_FOR_APPROVAL"
        assert len(run["steps"]) == 3

        approval_response = client.post(
            f"/api/agentic/runs/{run['run_id']}/approval",
            json={
                "decision": "REJECT",
                "comment": "Human review rejected this proposal.",
            },
        )

        assert approval_response.status_code == 200
        assert approval_response.json()["status"] == "CANCELLED"

        trace_response = client.get(
            f"/api/agentic/runs/{run['run_id']}"
        )

        assert trace_response.status_code == 200
        assert trace_response.json()["approval"]["decision"] == "REJECT"

        delete_response = client.delete(
            f"/api/agentic/runs/{run['run_id']}"
        )

        assert delete_response.status_code == 200
        assert delete_response.json() == {
            "deleted": True,
            "run_id": run["run_id"],
        }
        assert client.get(
            f"/api/agentic/runs/{run['run_id']}"
        ).status_code == 404
    finally:
        app.dependency_overrides.pop(
            get_agentic_workflow_service,
            None,
        )
