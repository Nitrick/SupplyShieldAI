
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GdeltArticleContentRepository:
    """Stores fetched article content independently of GDELT event records."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS gdelt_article_content (
                    article_id INTEGER PRIMARY KEY,
                    fetch_status TEXT NOT NULL,
                    final_url TEXT,
                    http_status INTEGER,
                    content_type TEXT,
                    title TEXT,
                    extracted_text TEXT,
                    content_hash TEXT,
                    fetched_at TEXT,
                    extractor_version TEXT,
                    error_code TEXT,
                    error_message TEXT,
                    FOREIGN KEY (article_id)
                        REFERENCES gdelt_source_articles(article_id)
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_article_content_status
                ON gdelt_article_content(fetch_status)
            """)

    def get_articles_to_fetch(
        self,
        limit: int = 25,
        retry_failed: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Return articles eligible for content fetching, prioritized by
        their latest article-level relevance assessment.

        Priority:
        1. POTENTIAL_RELEVANCE
        2. INSUFFICIENT_EVIDENCE

        NOT_SUPPLY_CHAIN_RELEVANT and unassessed articles are excluded.

        Failed fetches are included only when retry_failed=True.
        """
        if limit < 1:
            raise ValueError("Fetch limit must be greater than zero.")

        relevance_statuses = [
            "POTENTIAL_RELEVANCE",
            "INSUFFICIENT_EVIDENCE",
        ]

        fetch_statuses = ["PENDING"]

        if retry_failed:
            fetch_statuses.extend([
                "FETCH_FAILED",
                "EXTRACTION_FAILED",
                "HTTP_ERROR",
            ])

        relevance_placeholders = ",".join(
            "?" for _ in relevance_statuses
        )
        fetch_placeholders = ",".join(
            "?" for _ in fetch_statuses
        )

        query = f"""
            SELECT
                a.article_id,
                a.canonical_url,
                a.source_domain
            FROM gdelt_source_articles a
            INNER JOIN gdelt_article_relevance r
                ON r.article_id = a.article_id
            LEFT JOIN gdelt_article_content c
                ON c.article_id = a.article_id
            WHERE r.relevance_status IN (
                {relevance_placeholders}
            )
            AND (
                c.article_id IS NULL
                OR c.fetch_status IN ({fetch_placeholders})
            )
            ORDER BY
                CASE r.relevance_status
                    WHEN 'POTENTIAL_RELEVANCE' THEN 1
                    WHEN 'INSUFFICIENT_EVIDENCE' THEN 2
                    ELSE 3
                END,
                r.supporting_event_count DESC,
                r.insufficient_event_count DESC,
                a.article_id ASC
            LIMIT ?
        """

        parameters = [
            *relevance_statuses,
            *fetch_statuses,
            limit,
        ]

        with self._connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [dict(row) for row in rows]

    def save_content(self, item: dict[str, Any]) -> None:
        text = item.get("extracted_text")
        content_hash = (
            hashlib.sha256(text.encode("utf-8")).hexdigest()
            if text else None
        )

        with self._connect() as connection:
            connection.execute("""
                INSERT INTO gdelt_article_content (
                    article_id,
                    fetch_status,
                    final_url,
                    http_status,
                    content_type,
                    title,
                    extracted_text,
                    content_hash,
                    fetched_at,
                    extractor_version,
                    error_code,
                    error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_id) DO UPDATE SET
                    fetch_status = excluded.fetch_status,
                    final_url = excluded.final_url,
                    http_status = excluded.http_status,
                    content_type = excluded.content_type,
                    title = excluded.title,
                    extracted_text = excluded.extracted_text,
                    content_hash = excluded.content_hash,
                    fetched_at = excluded.fetched_at,
                    extractor_version = excluded.extractor_version,
                    error_code = excluded.error_code,
                    error_message = excluded.error_message
            """, (
                item["article_id"],
                item["fetch_status"],
                item.get("final_url"),
                item.get("http_status"),
                item.get("content_type"),
                item.get("title"),
                text,
                content_hash,
                datetime.now(timezone.utc).isoformat(),
                item.get("extractor_version"),
                item.get("error_code"),
                item.get("error_message"),
            ))

    def get_contents(
        self,
        limit: int = 25,
        offset: int = 0,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT
                c.article_id,
                a.canonical_url,
                a.source_domain,
                c.fetch_status,
                c.final_url,
                c.http_status,
                c.content_type,
                c.title,
                SUBSTR(c.extracted_text, 1, 500) AS content_preview,
                c.content_hash,
                c.fetched_at,
                c.extractor_version,
                c.error_code,
                c.error_message
            FROM gdelt_article_content c
            INNER JOIN gdelt_source_articles a
                ON a.article_id = c.article_id
        """

        parameters = []

        if status:
            query += " WHERE c.fetch_status = ?"
            parameters.append(status)

        query += """
            ORDER BY c.fetched_at DESC, c.article_id DESC
            LIMIT ? OFFSET ?
        """

        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [dict(row) for row in rows]

    def get_contents_count(
        self,
        status: str | None = None,
    ) -> int:
        query = """
            SELECT COUNT(*)
            FROM gdelt_article_content c
        """

        parameters = []

        if status:
            query += " WHERE c.fetch_status = ?"
            parameters.append(status)

        with self._connect() as connection:
            total = connection.execute(
                query,
                parameters,
            ).fetchone()[0]

        return total

    def get_content(self, article_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM gdelt_article_content
                WHERE article_id = ?
            """, (article_id,)).fetchone()

        return dict(row) if row else None

    def get_summary(self) -> dict[str, Any]:
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT fetch_status, COUNT(*) AS total
                FROM gdelt_article_content
                GROUP BY fetch_status
                ORDER BY total DESC
            """).fetchall()

            total_articles = connection.execute("""
                SELECT COUNT(*)
                FROM gdelt_source_articles
            """).fetchone()[0]

            total_processed = connection.execute("""
                SELECT COUNT(*)
                FROM gdelt_article_content
            """).fetchone()[0]

        return {
            "total_source_articles": total_articles,
            "total_processed": total_processed,
            "total_pending": total_articles - total_processed,
            "by_status": [dict(row) for row in rows],
        }
