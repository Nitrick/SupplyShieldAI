import sqlite3

from app.repositories.gdelt.content_quality_repository import (
    GdeltContentQualityRepository,
)
from app.services.gdelt.content_quality_assessment_service import (
    GdeltContentQualityAssessmentService,
)
from app.services.gdelt.content_quality_service import (
    GdeltContentQualityService,
)


def create_repository(tmp_path):
    database_path = tmp_path / "gdelt_quality_test.db"

    # Create the parent table required by the repository's foreign key.
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE gdelt_source_articles (
                article_id INTEGER PRIMARY KEY,
                canonical_url TEXT NOT NULL,
                source_domain TEXT NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO gdelt_source_articles (
                article_id,
                canonical_url,
                source_domain
            )
            VALUES (1, 'https://example.com/article/1', 'example.com')
        """)

    repository = GdeltContentQualityRepository(database_path)

    return repository, database_path


def create_article_content_table(database_path, fetched_at):
    text = build_article_text()

    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE gdelt_article_content (
                article_id INTEGER PRIMARY KEY,
                title TEXT,
                extracted_text TEXT,
                fetch_status TEXT NOT NULL,
                fetched_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO gdelt_article_content (
                article_id,
                title,
                extracted_text,
                fetch_status,
                fetched_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            1,
            "Supply Chain Logistics Disruption Report",
            text,
            "FETCHED",
            fetched_at,
        ))

    return text


def build_article_text():
    words = [
        "supply",
        "chain",
        "logistics",
        "disruption",
        "report",
        "operations",
        "transportation",
        "inventory",
        "procurement",
        "distribution",
    ]

    words.extend(f"detail{i}" for i in range(160))

    return " ".join(words)


def test_content_fingerprint_is_deterministic_and_includes_title():
    text = build_article_text()

    first = GdeltContentQualityAssessmentService.content_fingerprint(
        "Supply Chain Logistics Report",
        text,
    )

    repeated = GdeltContentQualityAssessmentService.content_fingerprint(
        "Supply Chain Logistics Report",
        text,
    )

    changed_title = (
        GdeltContentQualityAssessmentService.content_fingerprint(
            "Updated Supply Chain Report",
            text,
        )
    )

    changed_text = (
        GdeltContentQualityAssessmentService.content_fingerprint(
            "Supply Chain Logistics Report",
            text + " updated",
        )
    )

    assert first == repeated
    assert first != changed_title
    assert first != changed_text


def test_same_article_and_content_reuses_existing_assessment(tmp_path):
    repository, _ = create_repository(tmp_path)

    service = GdeltContentQualityAssessmentService(repository)

    title = "Supply Chain Logistics Disruption Report"
    text = build_article_text()

    first = service.assess_article(1, title, text)
    second = service.assess_article(1, title, text)

    assert first["reused"] is False
    assert second["reused"] is True
    assert first["content_hash"] == second["content_hash"]

    summary = repository.get_summary()

    assert summary["total_assessed"] == 1


def test_changed_title_creates_new_assessment_and_preserves_history(
    tmp_path,
):
    repository, _ = create_repository(tmp_path)

    service = GdeltContentQualityAssessmentService(repository)

    text = build_article_text()

    original = service.assess_article(
        1,
        "Supply Chain Logistics Disruption Report",
        text,
    )

    updated = service.assess_article(
        1,
        "Updated Supply Chain Operations Report",
        text,
    )

    assert original["reused"] is False
    assert updated["reused"] is False
    assert original["content_hash"] != updated["content_hash"]

    # Both fingerprints must remain available in the repository.
    original_record = repository.get_assessment(
        1,
        original["content_hash"],
        GdeltContentQualityService.RULE_VERSION,
    )

    updated_record = repository.get_assessment(
        1,
        updated["content_hash"],
        GdeltContentQualityService.RULE_VERSION,
    )

    assert original_record is not None
    assert updated_record is not None

    assert repository.get_summary()["total_assessed"] == 2


def test_changed_extracted_text_creates_new_assessment(tmp_path):
    repository, _ = create_repository(tmp_path)

    service = GdeltContentQualityAssessmentService(repository)

    title = "Supply Chain Logistics Disruption Report"
    original_text = build_article_text()
    updated_text = original_text + " Additional operational details."

    original = service.assess_article(
        1,
        title,
        original_text,
    )

    updated = service.assess_article(
        1,
        title,
        updated_text,
    )

    assert original["reused"] is False
    assert updated["reused"] is False
    assert original["content_hash"] != updated["content_hash"]

    assert repository.get_summary()["total_assessed"] == 2


def test_pending_assessment_uses_fetch_and_assessment_timestamps(
    tmp_path,
):
    repository, database_path = create_repository(tmp_path)

    create_article_content_table(
        database_path,
        "2026-11-18T00:00:00+00:00",
    )

    quality_version = GdeltContentQualityService.RULE_VERSION

    # No assessment exists, so the article must be pending.
    pending = repository.get_articles_pending_assessment(
        limit=10,
        quality_version=quality_version,
    )

    assert [item["article_id"] for item in pending] == [1]

    # Create an assessment.
    repository.save_assessment(
        article_id=1,
        content_hash="test-fingerprint",
        quality_version=quality_version,
        assessment={
            "quality_status": "ACCEPTABLE",
            "rule_version": quality_version,
        },
    )

    # Assessment is newer than the original fetch.
    pending = repository.get_articles_pending_assessment(
        limit=10,
        quality_version=quality_version,
    )

    assert pending == []

    # Simulate a subsequent fetch with a newer timestamp.
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            UPDATE gdelt_article_content
            SET fetched_at = ?
            WHERE article_id = 1
        """, ("9999-12-31T23:59:59+00:00",))

    pending = repository.get_articles_pending_assessment(
        limit=10,
        quality_version=quality_version,
    )

    assert [item["article_id"] for item in pending] == [1]

    # Simulate a new assessment completed after that fetch.
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            UPDATE gdelt_article_quality_assessments
            SET assessed_at = ?
            WHERE article_id = 1
              AND content_hash = ?
              AND quality_version = ?
        """, (
            "9999-12-31T23:59:59+00:00",
            "test-fingerprint",
            quality_version,
        ))

    pending = repository.get_articles_pending_assessment(
        limit=10,
        quality_version=quality_version,
    )

    assert pending == []


def test_new_quality_version_requires_new_assessment(tmp_path):
    repository, database_path = create_repository(tmp_path)

    create_article_content_table(
        database_path,
        "2026-11-18T00:00:00+00:00",
    )

    old_version = "GDELT-CONTENT-QUALITY-OLD"
    current_version = GdeltContentQualityService.RULE_VERSION

    repository.save_assessment(
        article_id=1,
        content_hash="test-fingerprint",
        quality_version=old_version,
        assessment={
            "quality_status": "ACCEPTABLE",
            "rule_version": old_version,
        },
    )

    pending = repository.get_articles_pending_assessment(
        limit=10,
        quality_version=current_version,
    )

    assert [item["article_id"] for item in pending] == [1]

    # The old assessment must remain preserved.
    old_record = repository.get_assessment(
        1,
        "test-fingerprint",
        old_version,
    )

    assert old_record is not None
