import sqlite3

import pytest

from app.repositories.incident_correlation_repository import (
    IncidentCorrelationRepository,
)


@pytest.fixture
def repository(tmp_path):
    database_path = tmp_path / "correlation_test.db"

    # The production incident table already exists in the GDELT database.
    # Create its minimal parent schema for isolated repository tests.
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE supply_chain_incidents (
                incident_id TEXT PRIMARY KEY
            )
        """)
        connection.execute("""
            INSERT INTO supply_chain_incidents (incident_id)
            VALUES ('INC-001')
        """)

    return IncidentCorrelationRepository(database_path)


def test_empty_database_returns_empty_results(repository):
    assert repository.list_correlations() == []
    assert repository.list_assessments() == []
    assert repository.get_summary() == {
        "correlation_count": 0,
        "assessment_count": 0,
        "evidence_count": 0,
    "assessment_status_counts": {
        "ASSESSED": 0,
        "EVIDENCE_COLLECTED": 0,
        "NO_OPERATIONAL_LINKS": 0,
        "PENDING": 0,
        "REVIEW_REQUIRED": 0,
    },
    }


def test_save_and_retrieve_correlation(repository):
    correlation_id = repository.save_correlation(
        incident_id="INC-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        match_type="EXACT_ENTITY",
        match_strength="STRONG",
        matched_attributes={"supplier_name": "Global Raw Materials Ltd"},
    )

    result = repository.get_correlation(correlation_id)

    assert result is not None
    assert result["incident_id"] == "INC-001"
    assert result["entity_id"] == "SUP-001"
    assert result["matched_attributes"]["supplier_name"] == (
        "Global Raw Materials Ltd"
    )


def test_duplicate_correlation_is_idempotent(repository):
    arguments = {
        "incident_id": "INC-001",
        "entity_type": "PRODUCT",
        "entity_id": "RM-001",
        "match_type": "COMMODITY_COUNTRY",
        "match_strength": "MODERATE",
        "matched_attributes": {"commodity": "steel"},
    }

    first = repository.save_correlation(**arguments)
    second = repository.save_correlation(**arguments)

    assert first == second
    assert len(repository.list_correlations()) == 1


def test_correlation_rejects_unknown_incident(repository):
    with pytest.raises(sqlite3.IntegrityError):
        repository.save_correlation(
            incident_id="MISSING",
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            match_type="EXACT_ENTITY",
            match_strength="STRONG",
        )


def test_invalid_contract_value_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.save_correlation(
            incident_id="INC-001",
            entity_type="UNKNOWN",
            entity_id="SUP-001",
            match_type="EXACT_ENTITY",
            match_strength="STRONG",
        )


def test_save_assessment_and_evidence(repository):
    correlation_id = repository.save_correlation(
        incident_id="INC-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        match_type="EXACT_ENTITY",
        match_strength="STRONG",
    )

    assessment_id = repository.save_assessment(
        incident_id="INC-001",
        correlation_id=correlation_id,
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        incident_status="CONFIRMED",
        correlation_status="MATCHED",
        exposure_level="HIGH",
        risk_severity="HIGH",
        assessment_reason="Confirmed incident matches an active supplier.",
        evidence=[
            {
                "evidence_source": "GDELT",
                "source_reference_id": "INC-001",
                "evidence_type": "INCIDENT_MATCH",
                "evidence_details": {"reason": "Exact supplier match"},
            },
            {
                "evidence_source": "SUPPLIER",
                "source_reference_id": "SUP-001",
                "evidence_type": "SUPPLIER_DEPENDENCY",
                "evidence_details": {"status": "active"},
            },
        ],
    )

    result = repository.get_assessment(assessment_id)

    assert result is not None
    assert result["risk_severity"] == "HIGH"
    assert len(result["evidence"]) == 2
    assert result["evidence"][0]["evidence_details"]


def test_assessment_is_idempotent_for_same_version(repository):
    arguments = {
        "incident_id": "INC-001",
        "entity_type": "LOCATION",
        "entity_id": "LOC-001",
        "incident_status": "CONFIRMED",
        "correlation_status": "REVIEW_REQUIRED",
        "exposure_level": "MEDIUM",
        "risk_severity": "MEDIUM",
        "assessment_reason": "Location requires review.",
    }

    first = repository.save_assessment(**arguments)
    second = repository.save_assessment(**arguments)

    assert first == second
    assert len(repository.list_assessments()) == 1


def test_assessment_evidence_replaced_atomically(repository):
    arguments = {
        "incident_id": "INC-001",
        "entity_type": "PRODUCT",
        "entity_id": "RM-001",
        "incident_status": "CONFIRMED",
        "correlation_status": "MATCHED",
        "exposure_level": "LOW",
        "risk_severity": "LOW",
        "assessment_reason": "Product exposure assessed.",
    }

    assessment_id = repository.save_assessment(
        **arguments,
        evidence=[{
            "evidence_source": "INVENTORY",
            "source_reference_id": "INV-001",
            "evidence_type": "INVENTORY_POSITION",
            "evidence_details": {"quantity": 100},
        }],
    )

    repository.save_assessment(
        **arguments,
        evidence=[{
            "evidence_source": "SHIPMENT",
            "source_reference_id": "SHIP-001",
            "evidence_type": "EXPECTED_ARRIVAL",
            "evidence_details": {"status": "in_transit"},
        }],
    )

    result = repository.get_assessment(assessment_id)

    assert len(result["evidence"]) == 1
    assert result["evidence"][0]["evidence_source"] == "SHIPMENT"


def test_invalid_evidence_does_not_create_assessment(repository):
    with pytest.raises(ValueError):
        repository.save_assessment(
            incident_id="INC-001",
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            incident_status="CONFIRMED",
            correlation_status="MATCHED",
            exposure_level="HIGH",
            risk_severity="HIGH",
            assessment_reason="Test assessment.",
            evidence=[{
                "evidence_source": "UNKNOWN",
                "source_reference_id": "X-001",
                "evidence_type": "TEST",
            }],
        )

    assert repository.list_assessments() == []


def test_assessment_rejects_missing_incident(repository):
    with pytest.raises(sqlite3.IntegrityError):
        repository.save_assessment(
            incident_id="MISSING",
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            incident_status="CONFIRMED",
            correlation_status="UNMATCHED",
            exposure_level="NONE",
            risk_severity="LOW",
            assessment_reason="No incident exists.",
        )


def test_list_filters_and_summary(repository):
    repository.save_correlation(
        incident_id="INC-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        match_type="EXACT_ENTITY",
        match_strength="STRONG",
    )

    repository.save_correlation(
        incident_id="INC-001",
        entity_type="PRODUCT",
        entity_id="RM-001",
        match_type="COMMODITY_COUNTRY",
        match_strength="MODERATE",
    )

    suppliers = repository.list_correlations(entity_type="SUPPLIER")

    assert len(suppliers) == 1
    assert suppliers[0]["entity_id"] == "SUP-001"
    assert repository.get_summary()["correlation_count"] == 2


def test_operational_evidence_and_unassessed_status_are_persisted(repository):
    correlation_id = repository.save_correlation(
        incident_id="INC-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        match_type="EXACT_ENTITY",
        match_strength="STRONG",
    )

    assessment_id = repository.save_assessment(
        incident_id="INC-001",
        correlation_id=correlation_id,
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        incident_status="CONFIRMED",
        correlation_status="MATCHED",
        assessment_status="EVIDENCE_COLLECTED",
        exposure_level="UNASSESSED",
        risk_severity="UNASSESSED",
        assessment_reason="Evidence collected; scoring policy is not configured.",
        evidence=[{
            "evidence_source": "OPERATIONAL",
            "source_reference_id": "INV-001",
            "evidence_type": "INVENTORY_CONTEXT",
            "evidence_details": {"freshness": "UNVERIFIED"},
        }],
    )

    result = repository.get_assessment(assessment_id)

    assert result["assessment_status"] == "EVIDENCE_COLLECTED"
    assert result["exposure_level"] == "UNASSESSED"
    assert result["risk_severity"] == "UNASSESSED"
    assert result["evidence"][0]["evidence_source"] == "OPERATIONAL"


def test_supplied_correlation_must_match_entity(repository):
    correlation_id = repository.save_correlation(
        incident_id="INC-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        match_type="EXACT_ENTITY",
        match_strength="STRONG",
    )

    with pytest.raises(ValueError, match="same incident, entity type"):
        repository.save_assessment(
            incident_id="INC-001",
            correlation_id=correlation_id,
            entity_type="PRODUCT",
            entity_id="RM-001",
            incident_status="CONFIRMED",
            correlation_status="REVIEW_REQUIRED",
            exposure_level="UNASSESSED",
            risk_severity="UNASSESSED",
            assessment_reason="Correlation belongs to another entity.",
        )

    assert repository.list_assessments() == []


def test_supplied_correlation_must_match_incident(repository):
    with sqlite3.connect(repository.database_path) as connection:
        connection.execute(
            "INSERT INTO supply_chain_incidents (incident_id) VALUES (?)",
            ("INC-002",),
        )

    correlation_id = repository.save_correlation(
        incident_id="INC-001",
        entity_type="SUPPLIER",
        entity_id="SUP-001",
        match_type="EXACT_ENTITY",
        match_strength="STRONG",
    )

    with pytest.raises(ValueError, match="same incident, entity type"):
        repository.save_assessment(
            incident_id="INC-002",
            correlation_id=correlation_id,
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            incident_status="CONFIRMED",
            correlation_status="REVIEW_REQUIRED",
            exposure_level="UNASSESSED",
            risk_severity="UNASSESSED",
            assessment_reason="Correlation belongs to another incident.",
        )

    assert repository.list_assessments() == []


def test_missing_correlation_reference_is_rejected(repository):
    with pytest.raises(ValueError, match="does not reference an existing correlation"):
        repository.save_assessment(
            incident_id="INC-001",
            correlation_id="MISSING-CORRELATION",
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            incident_status="CONFIRMED",
            correlation_status="MATCHED",
            exposure_level="UNASSESSED",
            risk_severity="UNASSESSED",
            assessment_reason="Invalid correlation reference.",
        )

    assert repository.list_assessments() == []


def test_legacy_assessment_table_gets_migrated(repository):
    # Simulate a database created before assessment_status was introduced.
    with sqlite3.connect(repository.database_path) as connection:
        connection.execute(
            "ALTER TABLE operational_risk_assessments DROP COLUMN assessment_status"
        )

    migrated = IncidentCorrelationRepository(repository.database_path)

    with sqlite3.connect(repository.database_path) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(operational_risk_assessments)"
            ).fetchall()
        }

    assert "assessment_status" in columns

    assessment_id = migrated.save_assessment(
        incident_id="INC-001",
        entity_type="LOCATION",
        entity_id="LOC-001",
        incident_status="CONFIRMED",
        correlation_status="UNMATCHED",
        exposure_level="UNASSESSED",
        risk_severity="UNASSESSED",
        assessment_reason="Legacy database migration check.",
    )

    assert migrated.get_assessment(assessment_id)["assessment_status"] == "ASSESSED"


def test_blank_assessment_version_is_rejected(repository):
    with pytest.raises(ValueError, match="assessment_version is required"):
        repository.save_assessment(
            incident_id="INC-001",
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            incident_status="CONFIRMED",
            correlation_status="UNMATCHED",
            exposure_level="UNASSESSED",
            risk_severity="UNASSESSED",
            assessment_reason="Version validation.",
            assessment_version="   ",
        )


def test_blank_matching_rule_version_is_rejected(repository):
    with pytest.raises(ValueError, match="matching_rule_version is required"):
        repository.save_correlation(
            incident_id="INC-001",
            entity_type="SUPPLIER",
            entity_id="SUP-001",
            match_type="EXACT_ENTITY",
            match_strength="STRONG",
            matching_rule_version=" ",
        )

