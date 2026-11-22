import sqlite3

from app.repositories.gdelt.gdelt_repository import GdeltRepository
from app.repositories.gdelt.article_content_repository import (
    GdeltArticleContentRepository,
)
from app.repositories.gdelt.content_quality_repository import (
    GdeltContentQualityRepository,
)
from app.repositories.gdelt.context_analysis_repository import (
    GdeltContextAnalysisRepository,
)


def test_migration_does_not_backfill_future_quality_assessment(tmp_path):
    database_path = tmp_path / "context_test.db"

    GdeltRepository(database_path)
    content_repository = GdeltArticleContentRepository(database_path)
    GdeltContentQualityRepository(database_path)

    fetched_at = "2026-11-16T17:14:21.972645+00:00"
    quality_at = "2026-11-18T07:08:11.518639+00:00"

    stale_context_at = "2026-11-16T17:29:28.077591+00:00"
    fresh_context_at = "2026-11-19T08:00:00+00:00"

    article_ids = []

    for index, context_at in enumerate(
        [stale_context_at, fresh_context_at], start=1
    ):
        with sqlite3.connect(database_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO gdelt_source_articles (
                    canonical_url, source_domain
                )
                VALUES (?, ?)
                """,
                (
                    f"https://example.com/article-{index}",
                    "example.com",
                ),
            )
            article_id = cursor.lastrowid

        article_ids.append(article_id)

        content_repository.save_content({
            "article_id": article_id,
            "fetch_status": "FETCHED",
            "title": f"Test article {index}",
            "extracted_text": "This is sufficiently long test article content.",
        })

        with sqlite3.connect(database_path) as connection:
            connection.execute(
                """
                UPDATE gdelt_article_content
                SET fetched_at = ?
                WHERE article_id = ?
                """,
                (fetched_at, article_id),
            )

            connection.execute(
                """
                INSERT INTO gdelt_article_quality_assessments (
                    article_id,
                    content_hash,
                    quality_version,
                    quality_status,
                    assessment_json,
                    assessed_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    article_id,
                    f"hash-{article_id}",
                    "GDELT-CONTENT-QUALITY-1.2",
                    "ACCEPTABLE",
                    "{}",
                    quality_at,
                ),
            )

    # Simulate the legacy context table before provenance migration.
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE gdelt_article_context (
                article_id INTEGER PRIMARY KEY,
                context_status TEXT NOT NULL,
                supply_chain_score INTEGER NOT NULL,
                disruption_score INTEGER NOT NULL,
                evidence_json TEXT NOT NULL,
                reason TEXT NOT NULL,
                rule_version TEXT NOT NULL,
                assessed_at TEXT NOT NULL,
                FOREIGN KEY(article_id)
                    REFERENCES gdelt_source_articles(article_id)
            )
        """)

        for article_id, context_at in zip(
            article_ids,
            [stale_context_at, fresh_context_at],
        ):
            connection.execute(
                """
                INSERT INTO gdelt_article_context (
                    article_id,
                    context_status,
                    supply_chain_score,
                    disruption_score,
                    evidence_json,
                    reason,
                    rule_version,
                    assessed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article_id,
                    "INSUFFICIENT_CONTEXT",
                    1,
                    0,
                    "[]",
                    "Test context assessment",
                    "GDELT-CONTEXT-2.0",
                    context_at,
                ),
            )

    # Constructor performs the migration.
    repository = GdeltContextAnalysisRepository(database_path)

    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row

        stale = connection.execute(
            """
            SELECT *
            FROM gdelt_article_context
            WHERE article_id = ?
            """,
            (article_ids[0],),
        ).fetchone()

        fresh = connection.execute(
            """
            SELECT *
            FROM gdelt_article_context
            WHERE article_id = ?
            """,
            (article_ids[1],),
        ).fetchone()

    # A future quality assessment must not be backfilled
    # into an older context assessment.
    assert stale["quality_status"] is None
    assert stale["quality_version"] is None
    assert stale["quality_assessed_at"] is None
    assert stale["eligibility_status"] == "NOT_VALIDATED"

    # A quality assessment that predates context analysis
    # can safely be used as provenance.
    assert fresh["quality_status"] == "ACCEPTABLE"
    assert fresh["quality_version"] == "GDELT-CONTENT-QUALITY-1.2"
    assert fresh["quality_assessed_at"] == quality_at
    assert fresh["eligibility_status"] == "ELIGIBLE"

    selected = repository.get_articles_for_analysis(limit=10)

    # Only the stale article must be selected.
    assert [item["article_id"] for item in selected] == [article_ids[0]]

def test_save_assessments_uses_requested_quality_version(tmp_path):
    database_path = tmp_path / "quality_version_test.db"

    GdeltRepository(database_path)
    content_repository = GdeltArticleContentRepository(database_path)
    GdeltContentQualityRepository(database_path)

    with sqlite3.connect(database_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO gdelt_source_articles (
                canonical_url,
                source_domain
            )
            VALUES (?, ?)
            """,
            (
                "https://example.com/quality-version-test",
                "example.com",
            ),
        )
        article_id = cursor.lastrowid

    content_repository.save_content({
        "article_id": article_id,
        "fetch_status": "FETCHED",
        "title": "Port operations suspended",
        "extracted_text": "Test article content for quality version validation.",
    })

    from datetime import datetime, timezone

    quality_assessed_at = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(database_path) as connection:
        connection.executemany(
            """
            INSERT INTO gdelt_article_quality_assessments (
                article_id,
                content_hash,
                quality_version,
                quality_status,
                assessment_json,
                assessed_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    article_id,
                    "hash-v1.2",
                    "GDELT-CONTENT-QUALITY-1.2",
                    "REVIEW_REQUIRED",
                    "{}",
                    quality_assessed_at,
                ),
                (
                    article_id,
                    "hash-v1.3",
                    "TEST-QUALITY-1.3",
                    "ACCEPTABLE",
                    "{}",
                    quality_assessed_at,
                ),
            ],
        )

    repository = GdeltContextAnalysisRepository(database_path)

    assessments = [{
        "article_id": article_id,
        "context_status": "POTENTIAL_SUPPLY_CHAIN_RELEVANCE",
        "supply_chain_score": 2,
        "disruption_score": 1,
        "evidence": {
            "supply_chain": [],
            "disruption": [],
            "exclusion_phrases": [],
        },
        "reason": "Regression test for quality version provenance.",
    }]

    saved = repository.save_assessments(
        assessments,
        quality_version="TEST-QUALITY-1.3",
    )

    assert saved == 1

    with sqlite3.connect(database_path) as connection:
        connection.row_factory = sqlite3.Row

        result = connection.execute(
            """
            SELECT
                quality_status,
                quality_version,
                quality_assessed_at
            FROM gdelt_article_context
            WHERE article_id = ?
            """,
            (article_id,),
        ).fetchone()

    assert result["quality_status"] == "ACCEPTABLE"
    assert result["quality_version"] == "TEST-QUALITY-1.3"
    assert result["quality_assessed_at"] == quality_assessed_at


def test_save_assessments_rejects_when_latest_quality_assessment_is_not_acceptable(
    tmp_path,
):
    database_path = tmp_path / "latest_quality_test.db"

    GdeltRepository(database_path)
    content_repository = GdeltArticleContentRepository(database_path)
    GdeltContentQualityRepository(database_path)

    with sqlite3.connect(database_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO gdelt_source_articles (
                canonical_url,
                source_domain
            )
            VALUES (?, ?)
            """,
            (
                "https://example.com/latest-quality-test",
                "example.com",
            ),
        )
        article_id = cursor.lastrowid

    content_repository.save_content({
        "article_id": article_id,
        "fetch_status": "FETCHED",
        "title": "Port operations suspended",
        "extracted_text": "Test article content for latest quality validation.",
    })

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            UPDATE gdelt_article_content
            SET fetched_at = ?
            WHERE article_id = ?
            """,
            ("2026-11-19T08:00:00+00:00", article_id),
        )

        connection.executemany(
            """
            INSERT INTO gdelt_article_quality_assessments (
                article_id,
                content_hash,
                quality_version,
                quality_status,
                assessment_json,
                assessed_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    article_id,
                    "older-acceptable",
                    "TEST-QUALITY-1.3",
                    "ACCEPTABLE",
                    "{}",
                    "2026-11-19T09:00:00+00:00",
                ),
                (
                    article_id,
                    "newer-review-required",
                    "TEST-QUALITY-1.3",
                    "REVIEW_REQUIRED",
                    "{}",
                    "2026-11-19T10:00:00+00:00",
                ),
            ],
        )

    repository = GdeltContextAnalysisRepository(database_path)

    assessments = [{
        "article_id": article_id,
        "context_status": "POTENTIAL_SUPPLY_CHAIN_RELEVANCE",
        "supply_chain_score": 2,
        "disruption_score": 1,
        "evidence": {
            "supply_chain": [],
            "disruption": [],
            "exclusion_phrases": [],
        },
        "reason": "Latest quality assessment must take precedence.",
    }]

    import pytest

    with pytest.raises(ValueError, match="failed the current content quality gate"):
        repository.save_assessments(
            assessments,
            quality_version="TEST-QUALITY-1.3",
        )

    with sqlite3.connect(database_path) as connection:
        saved_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM gdelt_article_context
            WHERE article_id = ?
            """,
            (article_id,),
        ).fetchone()[0]

    assert saved_count == 0


def test_get_articles_for_analysis_reassesses_changed_versions(tmp_path):
    database_path = tmp_path / "context_version_reassessment_test.db"

    GdeltRepository(database_path)
    content_repository = GdeltArticleContentRepository(database_path)
    GdeltContentQualityRepository(database_path)

    repository = GdeltContextAnalysisRepository(database_path)

    quality_version = "TEST-QUALITY-2.0"
    old_quality_version = "TEST-QUALITY-1.0"

    fetched_at = "2026-11-18T08:00:00+00:00"
    quality_at = "2026-11-18T09:00:00+00:00"

    with sqlite3.connect(database_path) as connection:
        for article_id in (1, 2):
            connection.execute(
                """
                INSERT INTO gdelt_source_articles (
                    article_id, canonical_url, source_domain
                )
                VALUES (?, ?, ?)
                """,
                (
                    article_id,
                    f"https://example.com/version-test-{article_id}",
                    "example.com",
                ),
            )

    for article_id in (1, 2):
        content_repository.save_content({
            "article_id": article_id,
            "fetch_status": "FETCHED",
            "title": f"Test article {article_id}",
            "extracted_text": "Sufficient test content for context reassessment.",
        })

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            UPDATE gdelt_article_content
            SET fetched_at = ?
            WHERE article_id IN (1, 2)
            """,
            (fetched_at,),
        )

        for article_id in (1, 2):
            connection.execute(
                """
                INSERT INTO gdelt_article_quality_assessments (
                    article_id,
                    content_hash,
                    quality_version,
                    quality_status,
                    assessment_json,
                    assessed_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    article_id,
                    f"hash-{article_id}",
                    quality_version,
                    "ACCEPTABLE",
                    "{}",
                    quality_at,
                ),
            )

            context_rule_version = (
                "GDELT-CONTEXT-1.9"
                if article_id == 1
                else repository.RULE_VERSION
            )

            context_quality_version = (
                quality_version
                if article_id == 1
                else old_quality_version
            )

            connection.execute(
                """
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
                """,
                (
                    article_id,
                    "POTENTIAL_SUPPLY_CHAIN_RELEVANCE",
                    2,
                    1,
                    "[]",
                    "Test context assessment",
                    context_rule_version,
                    quality_at,
                    "ELIGIBLE",
                    "ACCEPTABLE",
                    context_quality_version,
                    quality_at,
                    "Test",
                ),
            )

    selected = repository.get_articles_for_analysis(
        limit=10,
        quality_version=quality_version,
    )

    assert [item["article_id"] for item in selected] == [1, 2]



def test_incident_candidate_count_requires_current_positive_context(tmp_path):
    database_path = tmp_path / "candidate_count.db"

    GdeltRepository(database_path)
    GdeltArticleContentRepository(database_path)
    GdeltContentQualityRepository(database_path)
    repository = GdeltContextAnalysisRepository(database_path)

    assessed_at = "2026-11-20T10:00:00+00:00"
    quality_version = "GDELT-CONTENT-QUALITY-1.2"

    cases = [
        ("POTENTIAL_SUPPLY_CHAIN_RELEVANCE", "GDELT-CONTEXT-2.0"),
        ("NOT_SUPPLY_CHAIN_RELEVANT", "GDELT-CONTEXT-2.0"),
        ("POTENTIAL_SUPPLY_CHAIN_RELEVANCE", "GDELT-CONTEXT-1.9"),
    ]

    with sqlite3.connect(database_path) as connection:
        for index, (context_status, context_version) in enumerate(
            cases, start=1
        ):
            article_id = connection.execute(
                """
                INSERT INTO gdelt_source_articles (
                    canonical_url, source_domain
                ) VALUES (?, ?)
                """,
                (
                    f"https://example.com/candidate-{index}",
                    "example.com",
                ),
            ).lastrowid

            connection.execute(
                """
                INSERT INTO gdelt_article_content (
                    article_id, fetch_status, title,
                    extracted_text, fetched_at
                ) VALUES (?, 'FETCHED', ?, ?, ?)
                """,
                (
                    article_id,
                    f"Article {index}",
                    "Article content",
                    assessed_at,
                ),
            )

            connection.execute(
                """
                INSERT INTO gdelt_article_quality_assessments (
                    article_id, content_hash, quality_version,
                    quality_status, assessment_json, assessed_at
                ) VALUES (?, ?, ?, 'ACCEPTABLE', '{}', ?)
                """,
                (
                    article_id,
                    f"hash-{index}",
                    quality_version,
                    assessed_at,
                ),
            )

            connection.execute(
                """
                INSERT INTO gdelt_article_context (
                    article_id, context_status, supply_chain_score,
                    disruption_score, evidence_json, reason, rule_version,
                    assessed_at, eligibility_status, quality_status,
                    quality_version, quality_assessed_at, eligibility_reason
                ) VALUES (?, ?, 2, 1, '{}', 'test', ?, ?,
                          'ELIGIBLE', 'ACCEPTABLE', ?, ?, 'quality accepted')
                """,
                (
                    article_id,
                    context_status,
                    context_version,
                    assessed_at,
                    quality_version,
                    assessed_at,
                ),
            )

    assert repository.get_incident_candidate_count(quality_version) == 1

