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
