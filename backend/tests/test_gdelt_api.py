
from fastapi.testclient import TestClient

from app.main import app
from app.api.routes import gdelt as gdelt_route
from app.services.gdelt.ingestion_service import (
    GdeltIngestionInProgress,
)


client = TestClient(app)


# ---------------------------------------------------------
# GET /api/gdelt/summary
# ---------------------------------------------------------

def test_gdelt_summary_returns_combined_summary(monkeypatch):
    class FakeGdeltRepository:
        def get_summary(self):
            return {"total_events": 100}

    class FakeClassificationRepository:
        def get_classification_summary(self):
            return {"total_classified_events": 100}

    class FakeAggregationService:
        def get_summary(self):
            return {"total_articles": 20}

    class FakeRelevanceService:
        RULE_VERSION = "TEST-RELEVANCE-1.0"

        def get_summary(self):
            return {"total_assessed_articles": 20}

    class FakeClassificationService:
        RULE_VERSION = "TEST-CLASSIFICATION-1.0"

    monkeypatch.setattr(
        gdelt_route, "gdelt_repository", FakeGdeltRepository()
    )
    monkeypatch.setattr(
        gdelt_route,
        "classification_repository",
        FakeClassificationRepository(),
    )
    monkeypatch.setattr(
        gdelt_route, "aggregation_service", FakeAggregationService()
    )
    monkeypatch.setattr(
        gdelt_route, "relevance_service", FakeRelevanceService()
    )
    monkeypatch.setattr(
        gdelt_route,
        "classification_service",
        FakeClassificationService(),
    )

    response = client.get("/api/gdelt/summary")

    assert response.status_code == 200

    data = response.json()

    assert data["database"]["total_events"] == 100
    assert data["classification"]["total_classified_events"] == 100
    assert data["articles"]["total_articles"] == 20
    assert data["relevance"]["total_assessed_articles"] == 20

    assert data["rule_versions"]["classification"] == (
        "TEST-CLASSIFICATION-1.0"
    )
    assert data["rule_versions"]["relevance"] == (
        "TEST-RELEVANCE-1.0"
    )


# ---------------------------------------------------------
# GET /api/gdelt/events
# ---------------------------------------------------------

def test_get_gdelt_events_returns_repository_results(monkeypatch):
    expected = {
        "total": 100,
        "total_returned": 2,
        "limit": 2,
        "offset": 0,
        "events": [{"event_id": "event-1"}, {"event_id": "event-2"}],
    }

    class FakeGdeltRepository:
        def get_events(self, **kwargs):
            assert kwargs["limit"] == 2
            assert kwargs["offset"] == 0
            return expected

    monkeypatch.setattr(
        gdelt_route, "gdelt_repository", FakeGdeltRepository()
    )

    response = client.get("/api/gdelt/events?limit=2")

    assert response.status_code == 200
    assert response.json() == expected


def test_get_gdelt_events_supports_filters(monkeypatch):
    class FakeGdeltRepository:
        def get_events(self, **kwargs):
            assert kwargs["event_code"] == "171"
            assert kwargs["action_country"] == "IN"
            assert kwargs["classification"] == "NEEDS_REVIEW"
            assert kwargs["from_date"] == "20261101"
            assert kwargs["to_date"] == "20261114"

            return {
                "total": 1,
                "total_returned": 1,
                "events": [{"event_id": "event-1"}],
            }

    monkeypatch.setattr(
        gdelt_route, "gdelt_repository", FakeGdeltRepository()
    )

    response = client.get(
        "/api/gdelt/events"
        "?event_code=171"
        "&action_country=IN"
        "&classification=NEEDS_REVIEW"
        "&from_date=20261101"
        "&to_date=20261114"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_get_gdelt_events_rejects_invalid_classification():
    response = client.get(
        "/api/gdelt/events?classification=UNKNOWN"
    )

    assert response.status_code == 400


def test_get_gdelt_events_rejects_invalid_country_length():
    response = client.get(
        "/api/gdelt/events?action_country=IND"
    )

    assert response.status_code == 422


def test_get_gdelt_events_rejects_invalid_date_format():
    response = client.get(
        "/api/gdelt/events?from_date=2026-11-14"
    )

    assert response.status_code == 400


def test_get_gdelt_events_rejects_invalid_date_range():
    response = client.get(
        "/api/gdelt/events"
        "?from_date=20261115"
        "&to_date=20261114"
    )

    assert response.status_code == 400


def test_get_gdelt_events_rejects_invalid_limit():
    response = client.get("/api/gdelt/events?limit=0")

    assert response.status_code == 422


def test_get_gdelt_events_rejects_negative_offset():
    response = client.get("/api/gdelt/events?offset=-1")

    assert response.status_code == 422


# ---------------------------------------------------------
# GET /api/gdelt/articles
# ---------------------------------------------------------

def test_get_gdelt_articles_returns_aggregated_articles(monkeypatch):
    expected = {
        "total_returned": 1,
        "limit": 10,
        "offset": 0,
        "classification_filter": None,
        "articles": [
            {
                "article_id": 101,
                "source_domain": "example.com",
                "total_events": 5,
            }
        ],
    }

    class FakeAggregationService:
        def get_articles(self, **kwargs):
            assert kwargs["limit"] == 10
            assert kwargs["offset"] == 0
            assert kwargs["classification"] is None
            return expected

    monkeypatch.setattr(
        gdelt_route,
        "aggregation_service",
        FakeAggregationService(),
    )

    response = client.get("/api/gdelt/articles?limit=10")

    assert response.status_code == 200
    assert response.json() == expected


def test_get_gdelt_articles_supports_classification_filter(monkeypatch):
    class FakeAggregationService:
        def get_articles(self, **kwargs):
            assert kwargs["classification"] == "POTENTIAL_SIGNAL"

            return {
                "total_returned": 1,
                "articles": [{"article_id": 101}],
            }

    monkeypatch.setattr(
        gdelt_route,
        "aggregation_service",
        FakeAggregationService(),
    )

    response = client.get(
        "/api/gdelt/articles?classification=POTENTIAL_SIGNAL"
    )

    assert response.status_code == 200
    assert response.json()["total_returned"] == 1


def test_get_gdelt_articles_rejects_invalid_classification():
    response = client.get(
        "/api/gdelt/articles?classification=UNKNOWN"
    )

    assert response.status_code == 400


def test_get_gdelt_articles_returns_empty_results(monkeypatch):
    class FakeAggregationService:
        def get_articles(self, **kwargs):
            return {
                "total_returned": 0,
                "articles": [],
            }

    monkeypatch.setattr(
        gdelt_route,
        "aggregation_service",
        FakeAggregationService(),
    )

    response = client.get(
        "/api/gdelt/articles?limit=10&offset=10000"
    )

    assert response.status_code == 200
    assert response.json()["total_returned"] == 0
    assert response.json()["articles"] == []


# ---------------------------------------------------------
# GET /api/gdelt/relevance
# ---------------------------------------------------------

def test_get_gdelt_relevance_returns_assessments(monkeypatch):
    expected = {
        "total_returned": 1,
        "limit": 10,
        "offset": 0,
        "status_filter": "POTENTIAL_RELEVANCE",
        "articles": [
            {
                "article_id": 101,
                "relevance_status": "POTENTIAL_RELEVANCE",
            }
        ],
    }

    class FakeRelevanceService:
        def get_articles(self, **kwargs):
            assert kwargs["limit"] == 10
            assert kwargs["offset"] == 0
            assert kwargs["status"] == "POTENTIAL_RELEVANCE"
            return expected

    monkeypatch.setattr(
        gdelt_route,
        "relevance_service",
        FakeRelevanceService(),
    )

    response = client.get(
        "/api/gdelt/relevance"
        "?status=POTENTIAL_RELEVANCE&limit=10"
    )

    assert response.status_code == 200
    assert response.json() == expected


def test_get_gdelt_relevance_rejects_invalid_status():
    response = client.get(
        "/api/gdelt/relevance?status=UNKNOWN"
    )

    assert response.status_code == 400


def test_get_gdelt_relevance_returns_empty_results(monkeypatch):
    class FakeRelevanceService:
        def get_articles(self, **kwargs):
            return {
                "total_returned": 0,
                "articles": [],
            }

    monkeypatch.setattr(
        gdelt_route,
        "relevance_service",
        FakeRelevanceService(),
    )

    response = client.get(
        "/api/gdelt/relevance"
        "?status=POTENTIAL_RELEVANCE&limit=10&offset=10000"
    )

    assert response.status_code == 200
    assert response.json()["total_returned"] == 0
    assert response.json()["articles"] == []


# ---------------------------------------------------------
# POST /api/gdelt/ingest
# ---------------------------------------------------------

def test_ingest_gdelt_returns_ingestion_result(monkeypatch):
    expected = {
        "inserted_events": 100,
        "duplicate_events": 0,
        "malformed_rows": 0,
    }

    class FakeIngestionService:
        def ingest_file(self, file_path):
            return expected

    monkeypatch.setattr(
        gdelt_route, "ingestion_service", FakeIngestionService()
    )

    response = client.post("/api/gdelt/ingest")

    assert response.status_code == 200
    assert response.json() == expected


def test_ingest_gdelt_returns_404_when_file_missing(monkeypatch):
    class FakeIngestionService:
        def ingest_file(self, file_path):
            raise FileNotFoundError("GDELT input file not found.")

    monkeypatch.setattr(
        gdelt_route, "ingestion_service", FakeIngestionService()
    )

    response = client.post("/api/gdelt/ingest")

    assert response.status_code == 404
    assert response.json()["detail"] == "GDELT input file not found."


def test_ingest_gdelt_returns_400_for_invalid_file(monkeypatch):
    class FakeIngestionService:
        def ingest_file(self, file_path):
            raise ValueError("Invalid GDELT file.")

    monkeypatch.setattr(
        gdelt_route, "ingestion_service", FakeIngestionService()
    )

    response = client.post("/api/gdelt/ingest")

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid GDELT file."


def test_ingest_gdelt_returns_409_when_run_is_already_active(monkeypatch):
    class FakeIngestionService:
        def ingest_file(self, file_path):
            raise GdeltIngestionInProgress(
                "A GDELT ingestion is already running."
            )

    monkeypatch.setattr(
        gdelt_route, "ingestion_service", FakeIngestionService()
    )

    response = client.post("/api/gdelt/ingest")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "A GDELT ingestion is already running."
    )


# ---------------------------------------------------------
# POST /api/gdelt/classify
# ---------------------------------------------------------

def test_classify_gdelt_returns_classification_result(monkeypatch):
    expected = {
        "total_classified": 100,
        "rule_version": "TEST-1.0",
    }

    class FakeClassificationService:
        def classify_all_events(self):
            return expected

    monkeypatch.setattr(
        gdelt_route,
        "classification_service",
        FakeClassificationService(),
    )

    response = client.post("/api/gdelt/classify")

    assert response.status_code == 200
    assert response.json() == expected


def test_classify_gdelt_returns_500_on_failure(monkeypatch):
    class FakeClassificationService:
        def classify_all_events(self):
            raise RuntimeError("Test classification failure.")

    monkeypatch.setattr(
        gdelt_route,
        "classification_service",
        FakeClassificationService(),
    )

    response = client.post("/api/gdelt/classify")

    assert response.status_code == 500
    assert "GDELT classification failed" in response.json()["detail"]


# ---------------------------------------------------------
# POST /api/gdelt/assess
# ---------------------------------------------------------

def test_assess_gdelt_returns_relevance_result(monkeypatch):
    expected = {
        "articles_assessed": 20,
        "rule_version": "TEST-1.0",
    }

    class FakeRelevanceService:
        def assess_all_articles(self):
            return expected

    monkeypatch.setattr(
        gdelt_route,
        "relevance_service",
        FakeRelevanceService(),
    )

    response = client.post("/api/gdelt/assess")

    assert response.status_code == 200
    assert response.json() == expected


def test_assess_gdelt_returns_500_on_failure(monkeypatch):
    class FakeRelevanceService:
        def assess_all_articles(self):
            raise RuntimeError("Test assessment failure.")

    monkeypatch.setattr(
        gdelt_route,
        "relevance_service",
        FakeRelevanceService(),
    )

    response = client.post("/api/gdelt/assess")

    assert response.status_code == 500
    assert "GDELT relevance assessment failed" in (
        response.json()["detail"]
    )


def test_gdelt_pipeline_summary_returns_all_persisted_stages(monkeypatch):
    class FakeSummary:
        RULE_VERSION = "TEST-RULE"

        def get_summary(self):
            return {"ready": True}

    class FakeClassificationRepository(FakeSummary):
        def get_classification_summary(self):
            return {"ready": True}

    class FakeClassificationService:
        RULE_VERSION = "TEST-CLASSIFICATION"

    class FakeContextRepository(FakeSummary):
        RULE_VERSION = "TEST-CONTEXT"

        def get_incident_candidate_count(self, quality_version):
            assert quality_version == "TEST-QUALITY"
            return 3

    class FakeContextService:
        RULE_VERSION = "TEST-CONTEXT"

    class FakeQualityAssessmentService:
        class QualityService:
            RULE_VERSION = "TEST-QUALITY"

        quality_service = QualityService()

    class FakeIncidentPipeline:
        PIPELINE_VERSION = "TEST-PIPELINE"

        class ExtractionService:
            RULE_VERSION = "TEST-EXTRACTION"

        extraction_service = ExtractionService()

    monkeypatch.setattr(gdelt_route, "gdelt_repository", FakeSummary())
    monkeypatch.setattr(
        gdelt_route,
        "classification_repository",
        FakeClassificationRepository(),
    )
    monkeypatch.setattr(
        gdelt_route,
        "classification_service",
        FakeClassificationService(),
    )
    monkeypatch.setattr(gdelt_route, "aggregation_service", FakeSummary())
    monkeypatch.setattr(gdelt_route, "relevance_service", FakeSummary())
    monkeypatch.setattr(
        gdelt_route, "article_content_repository", FakeSummary()
    )
    monkeypatch.setattr(
        gdelt_route, "content_quality_repository", FakeSummary()
    )
    monkeypatch.setattr(
        gdelt_route, "context_analysis_repository", FakeContextRepository()
    )
    monkeypatch.setattr(
        gdelt_route, "context_analysis_service", FakeContextService()
    )
    monkeypatch.setattr(
        gdelt_route, "incident_repository", FakeSummary()
    )
    monkeypatch.setattr(
        gdelt_route,
        "content_quality_assessment_service",
        FakeQualityAssessmentService(),
    )
    monkeypatch.setattr(
        gdelt_route,
        "incident_pipeline_service",
        FakeIncidentPipeline(),
    )

    response = client.get("/api/gdelt/pipeline/summary")

    assert response.status_code == 200

    data = response.json()

    assert data["article_content"]["ready"] is True
    assert data["content_quality"]["ready"] is True
    assert data["context"]["ready"] is True
    assert data["incidents"]["ready"] is True
    assert data["incident_candidates"]["total"] == 3
    assert data["pipeline_versions"]["incident_pipeline"] == "TEST-PIPELINE"
