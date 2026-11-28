
import sqlite3

import pytest

from app.repositories.gdelt.article_content_repository import (
    GdeltArticleContentRepository,
)


def create_repository(tmp_path):
    database_path = tmp_path / "gdelt_test.db"

    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE gdelt_source_articles (
                article_id INTEGER PRIMARY KEY,
                canonical_url TEXT NOT NULL,
                source_domain TEXT NOT NULL,
                created_at TEXT,
                updated_at TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE gdelt_article_relevance (
                article_id INTEGER PRIMARY KEY,
                relevance_status TEXT NOT NULL,
                reason TEXT NOT NULL,
                supporting_event_count INTEGER NOT NULL,
                insufficient_event_count INTEGER NOT NULL,
                out_of_scope_event_count INTEGER NOT NULL,
                evidence_basis TEXT NOT NULL,
                rule_version TEXT NOT NULL,
                assessed_at TEXT NOT NULL,
                FOREIGN KEY (article_id)
                    REFERENCES gdelt_source_articles(article_id)
            )
        """)

    repository = GdeltArticleContentRepository(database_path)

    return repository, database_path


def add_article(
    database_path,
    article_id,
    relevance_status=None,
    supporting_event_count=0,
    insufficient_event_count=0,
    fetch_status=None,
):
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            INSERT INTO gdelt_source_articles (
                article_id,
                canonical_url,
                source_domain
            )
            VALUES (?, ?, ?)
        """, (
            article_id,
            f"https://example.com/article/{article_id}",
            "example.com",
        ))

        if relevance_status is not None:
            connection.execute("""
                INSERT INTO gdelt_article_relevance (
                    article_id,
                    relevance_status,
                    reason,
                    supporting_event_count,
                    insufficient_event_count,
                    out_of_scope_event_count,
                    evidence_basis,
                    rule_version,
                    assessed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                article_id,
                relevance_status,
                "Test assessment",
                supporting_event_count,
                insufficient_event_count,
                0,
                "TEST",
                "GDELT-ARTICLE-RELEVANCE-1.0",
                "2026-11-18T00:00:00+00:00",
            ))

        if fetch_status is not None:
            connection.execute("""
                INSERT INTO gdelt_article_content (
                    article_id,
                    fetch_status
                )
                VALUES (?, ?)
            """, (article_id, fetch_status))


def test_prioritizes_potential_relevance_before_insufficient_evidence(
    tmp_path,
):
    repository, database_path = create_repository(tmp_path)

    add_article(
        database_path,
        article_id=1,
        relevance_status="POTENTIAL_RELEVANCE",
        supporting_event_count=2,
    )
    add_article(
        database_path,
        article_id=2,
        relevance_status="INSUFFICIENT_EVIDENCE",
        supporting_event_count=99,
    )
    add_article(
        database_path,
        article_id=3,
        relevance_status="NOT_SUPPLY_CHAIN_RELEVANT",
        supporting_event_count=100,
    )
    add_article(
        database_path,
        article_id=4,
        relevance_status=None,
    )
    add_article(
        database_path,
        article_id=5,
        relevance_status="POTENTIAL_RELEVANCE",
        supporting_event_count=5,
    )
    add_article(
        database_path,
        article_id=6,
        relevance_status="POTENTIAL_RELEVANCE",
        supporting_event_count=100,
        fetch_status="FETCHED",
    )
    add_article(
        database_path,
        article_id=7,
        relevance_status="POTENTIAL_RELEVANCE",
        supporting_event_count=3,
        fetch_status="PENDING",
    )

    results = repository.get_articles_to_fetch()

    assert [item["article_id"] for item in results] == [
        5,
        7,
        1,
        2,
    ]


def test_failed_articles_are_included_only_when_retry_enabled(
    tmp_path,
):
    repository, database_path = create_repository(tmp_path)

    add_article(
        database_path,
        article_id=10,
        relevance_status="POTENTIAL_RELEVANCE",
        supporting_event_count=2,
        fetch_status="HTTP_ERROR",
    )
    add_article(
        database_path,
        article_id=11,
        relevance_status="INSUFFICIENT_EVIDENCE",
        supporting_event_count=99,
        fetch_status="FETCH_FAILED",
    )
    add_article(
        database_path,
        article_id=12,
        relevance_status="NOT_SUPPLY_CHAIN_RELEVANT",
        fetch_status="HTTP_ERROR",
    )
    add_article(
        database_path,
        article_id=13,
        relevance_status="POTENTIAL_RELEVANCE",
        fetch_status="FETCHED",
    )
    add_article(
        database_path,
        article_id=14,
        relevance_status="POTENTIAL_RELEVANCE",
        supporting_event_count=1,
        fetch_status="EXTRACTION_FAILED",
    )

    default_results = repository.get_articles_to_fetch()

    assert default_results == []

    retry_results = repository.get_articles_to_fetch(
        retry_failed=True,
    )

    assert [item["article_id"] for item in retry_results] == [
        10,
        14,
        11,
    ]


def test_respects_requested_batch_limit(tmp_path):
    repository, database_path = create_repository(tmp_path)

    for article_id in range(1, 6):
        add_article(
            database_path,
            article_id=article_id,
            relevance_status="POTENTIAL_RELEVANCE",
            supporting_event_count=article_id,
        )

    results = repository.get_articles_to_fetch(limit=2)

    assert len(results) == 2
    assert [item["article_id"] for item in results] == [5, 4]


def test_excludes_articles_without_relevance_assessment(tmp_path):
    repository, database_path = create_repository(tmp_path)

    add_article(
        database_path,
        article_id=1,
        relevance_status=None,
    )

    results = repository.get_articles_to_fetch()

    assert results == []


def test_rejects_non_positive_fetch_limit(tmp_path):
    repository, _ = create_repository(tmp_path)

    with pytest.raises(
        ValueError,
        match="Fetch limit must be greater than zero",
    ):
        repository.get_articles_to_fetch(limit=0)
