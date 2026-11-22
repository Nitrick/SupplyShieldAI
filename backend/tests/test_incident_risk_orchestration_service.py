import pytest

from app.services.incident_risk_orchestration_service import (
    IncidentRiskOrchestrationService,
)


class FakeIncidentRepository:
    def __init__(self, incidents):
        self.incidents = incidents
        self.calls = []

    def get_incidents(self, *, limit, offset):
        self.calls.append((limit, offset))
        return {
            "total": len(self.incidents),
            "limit": limit,
            "offset": offset,
            "incidents": self.incidents[offset:offset + limit],
        }


class FakeCorrelationService:
    def __init__(self, candidates_by_incident):
        self.candidates_by_incident = candidates_by_incident

    def correlate_incident(self, incident, operational_data):
        return self.candidates_by_incident.get(
            incident["incident_id"], []
        )


class FakeExposureService:
    def assess(
        self,
        candidate,
        operational_data,
        *,
        as_of=None,
        max_inventory_age_days=None,
    ):
        status = (
            "REVIEW_REQUIRED"
            if candidate["correlation_status"] == "REVIEW_REQUIRED"
            else "EVIDENCE_COLLECTED"
        )

        evidence = [{
            "source": "INVENTORY",
            "source_reference_id": "INV-001",
            "evidence_type": "INVENTORY_POSITION",
            "details": {"freshness": "UNVERIFIED"},
        }]

        return {
            "incident_id": candidate["incident_id"],
            "entity_type": candidate["entity_type"],
            "entity_id": candidate["entity_id"],
            "assessment_status": status,
            "review_reasons": (
                ["Human review required."]
                if status == "REVIEW_REQUIRED" else []
            ),
            "evidence_count": len(evidence),
            "evidence": evidence,
            "inventory_freshness": {"status": "UNVERIFIED"},
        }


class FakeCorrelationRepository:
    def __init__(self):
        self.correlations = []
        self.assessments = []

    def save_correlation(self, **kwargs):
        correlation_id = (
            f"COR-{kwargs['incident_id']}-{kwargs['entity_id']}"
        )
        self.correlations.append({
            "correlation_id": correlation_id,
            **kwargs,
        })
        return correlation_id

    def save_assessment(self, **kwargs):
        assessment_id = (
            f"ASM-{kwargs['incident_id']}-{kwargs['entity_id']}"
        )
        self.assessments.append({
            "assessment_id": assessment_id,
            **kwargs,
        })
        return assessment_id


def incident(incident_id):
    return {
        "incident_id": incident_id,
        "evidence_status": "CONFIRMED",
        "affected_entities": [],
        "commodities": [],
    }


def candidate(
    incident_id="INC-001",
    *,
    match_type="EXACT_ENTITY",
    strength="STRONG",
    correlation_status="MATCHED",
    ambiguous=False,
):
    return {
        "incident_id": incident_id,
        "entity_type": "SUPPLIER",
        "entity_id": "SUP-001",
        "entity_name": "Supplier One",
        "incident_status": "CONFIRMED",
        "match_type": match_type,
        "strength": strength,
        "correlation_status": correlation_status,
        "matching_rule_version": "INCIDENT-ENTITY-MATCH-1.0",
        "ambiguous": ambiguous,
        "evidence": [{
            "source": "GDELT",
            "field": "affected_entities",
            "value": "Supplier One",
        }],
        "explanation": "Exact supplier match.",
    }


def build_service(
    incidents,
    candidates_by_incident,
    *,
    page_size=2,
):
    incident_repo = FakeIncidentRepository(incidents)
    correlation_repo = FakeCorrelationRepository()
    loader_calls = []

    def load_data():
        loader_calls.append(True)
        return {"suppliers": [], "products": [], "inventory": []}

    service = IncidentRiskOrchestrationService(
        incident_repository=incident_repo,
        correlation_repository=correlation_repo,
        correlation_service=FakeCorrelationService(candidates_by_incident),
        exposure_service=FakeExposureService(),
        operational_data_loader=load_data,
    )

    return service, incident_repo, correlation_repo, loader_calls


def test_empty_incident_repository_returns_empty_summary():
    service, incident_repo, correlation_repo, loader_calls = build_service(
        [], {}
    )

    result = service.run()

    assert result["status"] == "COMPLETED"
    assert result["incidents_available"] == 0
    assert result["incidents_scanned"] == 0
    assert result["assessments_saved"] == 0
    assert result["results"] == []
    assert loader_calls == []
    assert correlation_repo.assessments == []


def test_confirmed_exact_match_persists_assessment_and_evidence():
    service, _, correlation_repo, loader_calls = build_service(
        [incident("INC-001")],
        {"INC-001": [candidate()]},
    )

    result = service.run()

    assert result["incidents_scanned"] == 1
    assert result["candidate_count"] == 1
    assert result["matched_entities"] == 1
    assert result["assessments_saved"] == 1
    assert result["evidence_records_saved"] == 1
    assert len(loader_calls) == 1

    saved = correlation_repo.assessments[0]
    assert saved["assessment_status"] == "EVIDENCE_COLLECTED"
    assert saved["exposure_level"] == "UNASSESSED"
    assert saved["risk_severity"] == "UNASSESSED"
    assert saved["evidence"][0]["evidence_source"] == "INVENTORY"
    assert saved["evidence"][0]["source_reference_id"] == "INV-001"


@pytest.mark.parametrize(
    ("match_type", "strength"),
    [
        ("SUPPLIER_COUNTRY", "WEAK"),
        ("COMMODITY_COUNTRY", "MODERATE"),
    ],
)
def test_contextual_matches_are_persisted_as_review_required(
    match_type, strength
):
    item = candidate(
        match_type=match_type,
        strength=strength,
        correlation_status="MATCHED",
    )
    service, _, correlation_repo, _ = build_service(
        [incident("INC-001")],
        {"INC-001": [item]},
    )

    result = service.run()

    assert result["review_required_entities"] == 1
    assert result["review_required_assessments"] == 1
    assert correlation_repo.assessments[0]["correlation_status"] == "REVIEW_REQUIRED"
    assert correlation_repo.assessments[0]["assessment_status"] == "REVIEW_REQUIRED"


def test_ambiguous_match_requires_review():
    service, _, correlation_repo, _ = build_service(
        [incident("INC-001")],
        {"INC-001": [candidate(ambiguous=True)]},
    )

    service.run()

    assert correlation_repo.assessments[0]["correlation_status"] == "REVIEW_REQUIRED"


def test_incident_without_candidates_is_reported_as_unmatched():
    service, _, correlation_repo, loader_calls = build_service(
        [incident("INC-001")],
        {"INC-001": []},
    )

    result = service.run()

    assert result["unmatched_incidents"] == 1
    assert result["assessments_saved"] == 0
    assert correlation_repo.assessments == []
    assert loader_calls == [True]


def test_multiple_pages_are_processed():
    incidents = [
        incident("INC-001"),
        incident("INC-002"),
        incident("INC-003"),
    ]
    candidates = {
        item["incident_id"]: [candidate(item["incident_id"])]
        for item in incidents
    }

    service, incident_repo, _, _ = build_service(
        incidents,
        candidates,
    )

    result = service.run(page_size=2)

    assert result["incidents_scanned"] == 3
    assert result["assessments_saved"] == 3
    assert incident_repo.calls == [(2, 0), (2, 2)]


def test_max_incidents_limits_processing():
    incidents = [
        incident("INC-001"),
        incident("INC-002"),
        incident("INC-003"),
    ]
    candidates = {
        item["incident_id"]: [candidate(item["incident_id"])]
        for item in incidents
    }

    service, _, _, _ = build_service(incidents, candidates)

    result = service.run(page_size=2, max_incidents=2)

    assert result["incidents_available"] == 3
    assert result["incidents_scanned"] == 2
    assert result["assessments_saved"] == 2


def test_operational_data_is_loaded_once_for_multiple_incidents():
    incidents = [incident("INC-001"), incident("INC-002")]
    candidates = {
        item["incident_id"]: [candidate(item["incident_id"])]
        for item in incidents
    }

    service, _, _, loader_calls = build_service(incidents, candidates)

    service.run()

    assert len(loader_calls) == 1


def test_invalid_page_size_is_rejected():
    service, _, _, _ = build_service([], {})

    with pytest.raises(ValueError, match="page_size"):
        service.run(page_size=501)


def test_invalid_max_incidents_is_rejected():
    service, _, _, _ = build_service([], {})

    with pytest.raises(ValueError, match="max_incidents"):
        service.run(max_incidents=-1)


def test_unknown_incident_status_is_rejected_before_persistence():
    item = candidate()
    item["incident_status"] = "UNKNOWN"

    service, _, correlation_repo, _ = build_service(
        [incident("INC-001")],
        {"INC-001": [item]},
    )

    with pytest.raises(ValueError, match="Unsupported incident status"):
        service.run()

    assert correlation_repo.correlations == []
    assert correlation_repo.assessments == []


def test_candidate_for_another_incident_is_rejected():
    service, _, correlation_repo, _ = build_service(
        [incident("INC-001")],
        {"INC-001": [candidate("INC-OTHER")]},
    )

    with pytest.raises(ValueError, match="does not match"):
        service.run()

    assert correlation_repo.correlations == []


def test_repository_database_paths_must_match(tmp_path):
    class PathRepository:
        def __init__(self, path):
            self.database_path = path

    with pytest.raises(ValueError, match="same database path"):
        IncidentRiskOrchestrationService(
            incident_repository=PathRepository(tmp_path / "gdelt.db"),
            correlation_repository=PathRepository(tmp_path / "correlation.db"),
            operational_data_loader=lambda: {},
        )
