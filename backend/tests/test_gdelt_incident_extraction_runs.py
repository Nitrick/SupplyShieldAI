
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

    saved = repository.save_extraction_run(
        article_id=1,
        content_hash="assessment-history-hash",
        pipeline_version="PIPELINE-1",
        quality_version="QUALITY-1",
        extraction_version="EXTRACT-1",
        quality_status="ACCEPTABLE",
        result=result,
        incidents=[confirmed_incident],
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
    
