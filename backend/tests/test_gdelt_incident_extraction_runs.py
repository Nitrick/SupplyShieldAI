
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
