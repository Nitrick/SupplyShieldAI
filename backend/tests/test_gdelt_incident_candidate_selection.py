
import sqlite3

from app.repositories.gdelt.context_analysis_repository import (
    GdeltContextAnalysisRepository,
)
from app.repositories.gdelt.gdelt_repository import GdeltRepository
from app.repositories.gdelt.content_quality_repository import (
    GdeltContentQualityRepository,
)

from app.repositories.gdelt.article_content_repository import (
    GdeltArticleContentRepository,
)


def test_incident_candidates_require_current_context_and_quality(
    tmp_path,
):
    database_path = tmp_path / "candidate_test.db"

    GdeltRepository(database_path)
    GdeltArticleContentRepository(database_path)
    GdeltContentQualityRepository(database_path)

    repository = GdeltContextAnalysisRepository(database_path)

    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS gdelt_article_content (
                article_id INTEGER PRIMARY KEY,
                title TEXT,
                extracted_text TEXT,
                fetch_status TEXT,
                fetched_at TEXT
            )
        """)

        for article_id in (1, 2, 3, 4, 5):
            connection.execute("""
                INSERT INTO gdelt_source_articles (
                    article_id,
                    canonical_url,
                    source_domain
                )
                VALUES (?, ?, ?)
            """, (
                article_id,
                f"https://example.com/{article_id}",
                "example.com",
            ))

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
                article_id,
                "Port operations suspended",
                "Example article content",
                "FETCHED",
                "2026-11-18T08:00:00+00:00",
            ))

        quality_version = "TEST-QUALITY-1.0"
        quality_timestamp = "2026-11-18T09:00:00+00:00"

        for article_id in (1, 2, 3, 4, 5):
            connection.execute("""
                INSERT INTO gdelt_article_quality_assessments (
                    article_id,
                    content_hash,
                    quality_version,
                    quality_status,
                    assessment_json,
                    assessed_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                article_id,
                f"hash-{article_id}",
                quality_version,
                "ACCEPTABLE",
                "{}",
                quality_timestamp,
            ))

            connection.execute("""
                INSERT INTO gdelt_article_context (
                    article_id,
                    context_status,
                    supply_chain_score,
                    disruption_score,
                    evidence_json,
                    reason,
                    rule_version,
                    assessed_at,
                    eligibility_status,
                    quality_status,
                    quality_version,
                    quality_assessed_at,
                    eligibility_reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                article_id,
                "POTENTIAL_SUPPLY_CHAIN_RELEVANCE",
                3,
                2,
                "[]",
                "Test",
                repository.RULE_VERSION,
                quality_timestamp,
                "ELIGIBLE",
                "ACCEPTABLE",
                quality_version,
                quality_timestamp,
                "Test",
            ))

        # Article 2: context is stale relative to quality assessment.
        connection.execute("""
            UPDATE gdelt_article_context
            SET assessed_at = '2026-11-18T08:30:00+00:00'
            WHERE article_id = 2
        """)

        # Article 3: context is not relevant.
        connection.execute("""
            UPDATE gdelt_article_context
            SET context_status = 'NOT_SUPPLY_CHAIN_RELEVANT'
            WHERE article_id = 3
        """)

        # Article 4: context eligibility is invalidated.
        connection.execute("""
            UPDATE gdelt_article_context
            SET eligibility_status = 'INVALIDATED'
            WHERE article_id = 4
        """)

        # Article 5: content was fetched again after quality and
        # context assessments, making the previous provenance stale.
        connection.execute("""
            UPDATE gdelt_article_content
            SET fetched_at = '2026-11-18T10:00:00+00:00'
            WHERE article_id = 5
        """)

    candidates = repository.get_incident_candidate_ids(
        quality_version="TEST-QUALITY-1.0",
        limit=100,
    )

    assert candidates == [1]

    assert repository.get_incident_candidate(
        article_id=1,
        quality_version="TEST-QUALITY-1.0",
    ) is not None

    assert repository.get_incident_candidate(
        article_id=2,
        quality_version="TEST-QUALITY-1.0",
    ) is None

    # Article 5: quality assessment predates the latest content fetch.
    assert repository.get_incident_candidate(
        article_id=5,
        quality_version="TEST-QUALITY-1.0",
    ) is None
