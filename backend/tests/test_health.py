from fastapi.testclient import TestClient

from app.main import app
from app.core.readiness import check_readiness


client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["application"] == "SupplyShield AI"


def test_health_endpoint():
    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["application"] == "SupplyShield AI"


def test_health_endpoint_returns_request_correlation_headers():
    response = client.get(
        "/api/health",
        headers={"X-Request-ID": "health-test-request"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "health-test-request"
    assert response.headers["X-Response-Time-Ms"]
    assert response.json()["request_id"] == "health-test-request"


def test_readiness_endpoint_reports_current_local_dependencies():
    response = client.get("/api/health/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ready"
    assert data["components"]["database"]["status"] == "ready"
    assert data["components"]["vector_store"]["status"] == "ready"


def test_readiness_check_reports_missing_dependencies_without_mutation(
    tmp_path,
):
    report = check_readiness(
        tmp_path / "missing.db",
        tmp_path / "missing-vector-store",
    )

    assert report["status"] == "not_ready"
    assert report["components"]["database"]["status"] == "unavailable"
    assert (
        report["components"]["vector_store"]["status"]
        == "unavailable"
    )
