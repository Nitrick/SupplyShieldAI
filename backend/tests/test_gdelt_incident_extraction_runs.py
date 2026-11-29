
import sqlite3

import pytest

from app.repositories.gdelt.incident_repository import (
    GdeltIncidentRepository,
)


def create_database(tmp_path):
    database_path = tmp_path / "incidents.db"

    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE gdelt_source_articles (
                article_id INTEGER PRIMARY KEY,
                canonical_url TEXT,
                source_domain TEXT
            )
        """)

        connection.execute("""
            INSERT INTO gdelt_source_articles (
                article_id,
                canonical_url,
                source_domain
            )
            VALUES (1, 'https://example.com/article', 'example.com')
        """)

    return database_path


def test_extraction_run_is_saved_and_retrievable(tmp_path):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    article_text = "No supply chain incident was reported."

    result = {
        "status": "NO_INCIDENTS_FOUND",
        "incident_count": 0,
        "incidents": [],
    }

    saved = repository.save_extraction_run(
        article_id=1,
        content_hash="hash-1",
        pipeline_version="PIPELINE-1",
        quality_version="QUALITY-1",
        extraction_version="EXTRACT-1",
        quality_status="ACCEPTABLE",
        result=result,
        incidents=[],
        article_text=article_text
    )

    assert saved["status"] == "NO_INCIDENTS_FOUND"

    retrieved = repository.get_extraction_run(
        1,
        "hash-1",
        "PIPELINE-1",
        "QUALITY-1",
        "EXTRACT-1",
    )

    assert retrieved is not None
    assert retrieved["run_id"] == saved["run_id"]
    assert retrieved["status"] == "NO_INCIDENTS_FOUND"


def test_duplicate_extraction_run_does_not_create_second_run(tmp_path):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    arguments = {
        "article_id": 1,
        "content_hash": "hash-1",
        "pipeline_version": "PIPELINE-1",
        "quality_version": "QUALITY-1",
        "extraction_version": "EXTRACT-1",
        "quality_status": "ACCEPTABLE",
        "article_text": "No supply chain incident was reported.",
        "result": {
            "status": "NO_INCIDENTS_FOUND",
            "incident_count": 0,
            "incidents": [],
        },
        "incidents": [],
    }

    first = repository.save_extraction_run(**arguments)
    second = repository.save_extraction_run(**arguments)

    assert first["run_id"] == second["run_id"]

    history = repository.get_extraction_runs(article_id=1)

    assert history["total"] == 1


def test_new_content_hash_creates_new_run(tmp_path):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    base = {
        "article_id": 1,
        "pipeline_version": "PIPELINE-1",
        "quality_version": "QUALITY-1",
        "extraction_version": "EXTRACT-1",
        "quality_status": "ACCEPTABLE",
        "result": {
            "status": "NO_INCIDENTS_FOUND",
            "incident_count": 0,
            "incidents": [],
        },
        "incidents": [],
        "article_text": "No supply chain incident was reported.",
    }

    first = repository.save_extraction_run(
        **base,
        content_hash="hash-1",
    )

    second = repository.save_extraction_run(
        **base,
        content_hash="hash-2",
    )

    assert first["run_id"] != second["run_id"]

    history = repository.get_extraction_runs(article_id=1)

    assert history["total"] == 2


def test_extraction_run_persists_all_impact_assessments(tmp_path):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    impact_assessments = [
        {
            "incident_type": "PORT_DISRUPTION",
            "incident_title": "Confirmed port disruption",
            "assessment": {
                "assessment_status": "COMPLETED",
                "overall_outcome": "CONFIRMED_SUPPLY_CHAIN_IMPACT",
                "qualifies_as_incident": True,
                "confidence": "HIGH",
            },
        },
        {
            "incident_type": "TRANSPORT_DISRUPTION",
            "incident_title": "Potential transport disruption",
            "assessment": {
                "assessment_status": "COMPLETED",
                "overall_outcome": "POTENTIAL_SUPPLY_CHAIN_IMPACT",
                "qualifies_as_incident": False,
                "confidence": "MEDIUM",
            },
        },
        {
            "incident_type": "OTHER",
            "incident_title": "General preparedness meeting",
            "assessment": {
                "assessment_status": "COMPLETED",
                "overall_outcome": "EVENT_ONLY",
                "qualifies_as_incident": False,
                "confidence": "LOW",
            },
        },
    ]

    confirmed_incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Confirmed port disruption",
        "description": "Port operations were suspended.",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [],
    }

    result = {
        "status": "INCIDENTS_SAVED",
        "extracted_incident_count": 3,
        "impact_assessment_count": 3,
        "impact_assessments": impact_assessments,
        "incident_count": 0,
        "incidents": [],
    }

    article_text = "Port operations were suspended."

    saved = repository.save_extraction_run(
        article_id=1,
        content_hash="assessment-history-hash",
        pipeline_version="PIPELINE-1",
        quality_version="QUALITY-1",
        extraction_version="EXTRACT-1",
        quality_status="ACCEPTABLE",
        result=result,
        incidents=[confirmed_incident],
        article_text=article_text
    )

    retrieved = repository.get_extraction_run(
        1,
        "assessment-history-hash",
        "PIPELINE-1",
        "QUALITY-1",
        "EXTRACT-1",
    )

    # Verify that the extraction run was persisted and retrieved.
    assert retrieved is not None
    assert retrieved["run_id"] == saved["run_id"]

    # All three assessments must survive JSON persistence.
    assert retrieved["impact_assessment_count"] == 3
    assert len(retrieved["impact_assessments"]) == 3

    outcomes = [
        item["assessment"]["overall_outcome"]
        for item in retrieved["impact_assessments"]
    ]

    assert outcomes == [
        "CONFIRMED_SUPPLY_CHAIN_IMPACT",
        "POTENTIAL_SUPPLY_CHAIN_IMPACT",
        "EVENT_ONLY",
    ]

    # Only the confirmed incident must be stored.
    assert retrieved["incident_count"] == 1
    assert len(retrieved["incidents"]) == 1
    assert retrieved["incidents"][0]["title"] == (
        "Confirmed port disruption"
    )

    # Verify actual incident-table persistence.
    assert repository.get_summary()["total_incidents"] == 1


def test_incident_detail_projects_its_content_impact_assessment(tmp_path):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "description": "Port operations were suspended.",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [],
    }

    saved = repository.save_extraction_run(
        article_id=1,
        content_hash="impact-detail-hash",
        pipeline_version="PIPELINE-1",
        quality_version="QUALITY-1",
        extraction_version="EXTRACT-1",
        quality_status="ACCEPTABLE",
        result={
            "status": "INCIDENTS_SAVED",
            "impact_assessment_count": 1,
            "impact_assessments": [{
                "incident": incident,
                "assessment": {
                    "assessment_version": "GDELT-SUPPLY-CHAIN-IMPACT-1.0",
                    "assessment_status": "COMPLETED",
                    "overall_outcome": "CONFIRMED_SUPPLY_CHAIN_IMPACT",
                    "qualifies_as_incident": True,
                    "impact_categories": ["PORT_DISRUPTION"],
                    "confidence": "HIGH",
                    "reason_codes": ["EXPLICIT_OPERATIONAL_DISRUPTION"],
                    "evidence": [{
                        "evidence_type": "IMPACT",
                        "text": "Port operations were suspended.",
                    }],
                    "limitations": [],
                    "review_required": False,
                },
            }],
        },
        incidents=[incident],
        article_text="Port operations were suspended.",
    )

    incident_id = saved["incidents"][0]["incident_id"]
    detail = repository.get_incident(incident_id)

    assert detail is not None
    assert len(detail["impact_assessments"]) == 1
    assert detail["impact_assessments"][0]["overall_outcome"] == (
        "CONFIRMED_SUPPLY_CHAIN_IMPACT"
    )
    assert detail["impact_assessments"][0]["qualifies_as_incident"] is True


def test_duplicate_extraction_run_does_not_duplicate_incident_or_evidence(
    tmp_path,
):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    evidence_text = "Port operations were suspended."

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Singapore port disruption",
        "description": evidence_text,
        "event_country": "Singapore",
        "event_location": "Port of Singapore",
        "event_start_date": "2026-11-14",
        "event_end_date": None,
        "affected_entities": [],
        "commodities": [],
        "operational_impact": "PORT_OPERATIONS_DISRUPTED",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": evidence_text,
                "start_offset": 0,
                "end_offset": len(evidence_text),
            }
        ],
    }

    arguments = {
        "article_id": 1,
        "content_hash": "incident-content-hash",
        "pipeline_version": "PIPELINE-1",
        "quality_version": "QUALITY-1",
        "extraction_version": "EXTRACT-1",
        "quality_status": "ACCEPTABLE",
        "result": {
            "status": "INCIDENTS_FOUND",
            "incident_count": 1,
            "incidents": [],
        },
        "incidents": [incident],
        "article_text": evidence_text
    }

    first = repository.save_extraction_run(**arguments)
    second = repository.save_extraction_run(**arguments)

    # The same idempotency key must return the original extraction run.
    assert first["run_id"] == second["run_id"]

    # Exactly one extraction run must exist.
    history = repository.get_extraction_runs(article_id=1)
    assert history["total"] == 1

    # Exactly one incident must be persisted.
    assert repository.get_summary()["total_incidents"] == 1

    # Verify incident, article link, and evidence persistence directly.
    with sqlite3.connect(database_path) as connection:
        incident_count = connection.execute(
            "SELECT COUNT(*) FROM supply_chain_incidents"
        ).fetchone()[0]

        article_link_count = connection.execute(
            "SELECT COUNT(*) FROM supply_chain_incident_articles"
        ).fetchone()[0]

        evidence_count = connection.execute(
            "SELECT COUNT(*) FROM supply_chain_incident_evidence"
        ).fetchone()[0]

    assert incident_count == 1
    assert article_link_count == 1
    assert evidence_count == 1


def test_failed_extraction_run_rolls_back_incident_and_evidence(tmp_path):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    # Force the final extraction-run INSERT to fail.
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TRIGGER reject_extraction_run
            BEFORE INSERT ON supply_chain_incident_extraction_runs
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'forced extraction-run insert failure'
                );
            END;
        """)

    evidence_text = "Port operations were suspended."

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Singapore port disruption",
        "description": evidence_text,
        "event_country": "Singapore",
        "event_location": "Port of Singapore",
        "event_start_date": "2026-11-14",
        "event_end_date": None,
        "affected_entities": [],
        "commodities": [],
        "operational_impact": "PORT_OPERATIONS_DISRUPTED",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": evidence_text,
                "start_offset": 0,
                "end_offset": len(evidence_text),
            }
        ],
    }

    with pytest.raises(
        sqlite3.IntegrityError,
        match="forced extraction-run insert failure",
    ):
        repository.save_extraction_run(
            article_id=1,
            content_hash="rollback-test-hash",
            pipeline_version="PIPELINE-1",
            quality_version="QUALITY-1",
            extraction_version="EXTRACT-1",
            quality_status="ACCEPTABLE",
            result={
                "status": "INCIDENTS_FOUND",
                "incident_count": 1,
                "incidents": [],
            },
            incidents=[incident],
            article_text=evidence_text,
        )

    # The entire transaction must have been rolled back.
    with sqlite3.connect(database_path) as connection:
        tables = [
            "supply_chain_incidents",
            "supply_chain_incident_articles",
            "supply_chain_incident_evidence",
            "supply_chain_incident_extraction_runs",
        ]

        for table in tables:
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 0, f"Partial records found in {table}"


@pytest.mark.parametrize(
    "invalid_evidence",
    [
        {
            "evidence_text": "Port operations were suspended!",
            "start_offset": 0,
            "end_offset": 30,
        },
        {
            "evidence_text": "Port operations were suspended.",
            "start_offset": 100,
            "end_offset": 130,
        },
        {
            "evidence_text": "Port operations were suspended.",
            "start_offset": None,
            "end_offset": None,
        },
        {
            "evidence_text": "Port operations were suspended.",
            "start_offset": True,
            "end_offset": 30,
        },
    ],
    ids=[
        "mismatched-evidence-text",
        "out-of-bounds-offsets",
        "missing-offsets",
        "boolean-offsets",
    ],
)
def test_invalid_evidence_rolls_back_entire_extraction_run(
    tmp_path,
    invalid_evidence,
):
    database_path = create_database(tmp_path)
    repository = GdeltIncidentRepository(database_path)

    article_text = "Port operations were suspended."
    evidence_text = article_text

    valid_incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Valid port disruption",
        "description": evidence_text,
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": evidence_text,
                "start_offset": 0,
                "end_offset": len(evidence_text),
            }
        ],
    }

    invalid_incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Invalid port disruption",
        "description": invalid_evidence["evidence_text"],
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                **invalid_evidence,
            }
        ],
    }

    with pytest.raises(ValueError):
        repository.save_extraction_run(
            article_id=1,
            content_hash="invalid-evidence-test",
            pipeline_version="PIPELINE-1",
            quality_version="QUALITY-1",
            extraction_version="EXTRACT-1",
            quality_status="ACCEPTABLE",
            result={
                "status": "INCIDENTS_FOUND",
                "incident_count": 2,
                "incidents": [],
            },
            incidents=[
                valid_incident,
                invalid_incident,
            ],
            article_text=article_text,
        )

    # Even the first valid incident must be rolled back.
    with sqlite3.connect(database_path) as connection:
        tables = [
            "supply_chain_incidents",
            "supply_chain_incident_articles",
            "supply_chain_incident_evidence",
            "supply_chain_incident_extraction_runs",
        ]

        for table in tables:
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 0, f"Partial records found in {table}"
