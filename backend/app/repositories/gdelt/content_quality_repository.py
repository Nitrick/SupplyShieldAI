
import json
import sqlite3

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GdeltContentQualityRepository:

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        self._ensure_schema()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _ensure_schema(self):
        with self._connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS gdelt_article_quality_assessments (
                    article_id INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    quality_version TEXT NOT NULL,
                    quality_status TEXT NOT NULL,
                    assessment_json TEXT NOT NULL,
                    assessed_at TEXT NOT NULL,

                    PRIMARY KEY (
                        article_id,
                        content_hash,
                        quality_version
                    ),

                    FOREIGN KEY(article_id)
                        REFERENCES gdelt_source_articles(article_id)
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_quality_assessments_status
                ON gdelt_article_quality_assessments(quality_status)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_quality_assessments_article
                ON gdelt_article_quality_assessments(article_id)
            """)

    def list_latest_assessments(
        self,
        limit: int = 25,
        offset: int = 0,
        quality_status: str | None = None,
        quality_version: str | None = None,
    ) -> dict[str, Any]:
        """
        Return the latest persisted quality assessment per article.

        Historical assessments remain available through list_assessments().
        This method is read-only and never recalculates quality.
        """
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        cte = """
            WITH ranked_assessments AS (
                SELECT
                    q.article_id,
                    q.content_hash,
                    q.quality_version,
                    q.quality_status,
                    q.assessment_json,
                    q.assessed_at,
                    ROW_NUMBER() OVER (
                        PARTITION BY q.article_id
                        ORDER BY
                            q.assessed_at DESC,
                            q.quality_version DESC,
                            q.content_hash DESC
                    ) AS row_number
                FROM gdelt_article_quality_assessments q
            ),
            latest_assessments AS (
                SELECT *
                FROM ranked_assessments
                WHERE row_number = 1
            )
        """

        conditions = []
        parameters = []

        if quality_status:
            conditions.append("q.quality_status = ?")
            parameters.append(quality_status)

        if quality_version:
            conditions.append("q.quality_version = ?")
            parameters.append(quality_version)

        where_clause = (
            " WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        with self._connect() as connection:
            total = connection.execute(
                cte + """
                    SELECT COUNT(*)
                    FROM latest_assessments q
                """ + where_clause,
                parameters,
            ).fetchone()[0]

            rows = connection.execute(
                cte + """
                    SELECT
                        q.article_id,
                        q.content_hash,
                        q.quality_version,
                        q.quality_status,
                        q.assessment_json,
                        q.assessed_at,
                        c.title,
                        a.canonical_url,
                        a.source_domain,
                        c.fetch_status,
                        c.fetched_at
                    FROM latest_assessments q
                    LEFT JOIN gdelt_article_content c
                        ON c.article_id = q.article_id
                    LEFT JOIN gdelt_source_articles a
                        ON a.article_id = q.article_id
                """ + where_clause + """
                    ORDER BY q.assessed_at DESC, q.article_id DESC
                    LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()

        assessments = []

        for row in rows:
            assessment = json.loads(row["assessment_json"])

            assessments.append({
                **assessment,
                "article_id": row["article_id"],
                "title": row["title"],
                "canonical_url": row["canonical_url"],
                "source_domain": row["source_domain"],
                "fetch_status": row["fetch_status"],
                "fetched_at": row["fetched_at"],
                "content_hash": row["content_hash"],
                "quality_version": row["quality_version"],
                "quality_status": row["quality_status"],
                "assessed_at": row["assessed_at"],
            })

        return {
            "total": total,
            "total_returned": len(assessments),
            "limit": limit,
            "offset": offset,
            "assessments": assessments,
        }
    def list_assessments(
        self,
        article_id: int,
    ) -> list[dict[str, Any]]:
        """
        Return all persisted quality assessments for an article.

        Read-only: does not calculate or save assessments.
        Results are ordered newest first.
        """
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT
                    content_hash,
                    quality_version,
                    quality_status,
                    assessment_json,
                    assessed_at
                FROM gdelt_article_quality_assessments
                WHERE article_id = ?
                ORDER BY assessed_at DESC, quality_version DESC
            """, (article_id,)).fetchall()

        assessments = []

        for row in rows:
            assessment = json.loads(row["assessment_json"])

            assessments.append({
                **assessment,
                "article_id": article_id,
                "content_hash": row["content_hash"],
                "quality_version": row["quality_version"],
                "quality_status": row["quality_status"],
                "assessed_at": row["assessed_at"],
            })

        return assessments
    def get_assessment(
        self,
        article_id: int,
        content_hash: str,
        quality_version: str,
    ) -> dict[str, Any] | None:

        with self._connect() as connection:
            row = connection.execute("""
                SELECT assessment_json, assessed_at
                FROM gdelt_article_quality_assessments
                WHERE article_id = ?
                  AND content_hash = ?
                  AND quality_version = ?
            """, (
                article_id,
                content_hash,
                quality_version,
            )).fetchone()

        if row is None:
            return None

        result = json.loads(row["assessment_json"])
        result["assessed_at"] = row["assessed_at"]

        return result

    def save_assessment(
        self,
        article_id: int,
        content_hash: str,
        quality_version: str,
        assessment: dict[str, Any],
    ) -> dict[str, Any]:

        assessed_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:

            connection.execute("""
                INSERT OR IGNORE INTO gdelt_article_quality_assessments (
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
                content_hash,
                quality_version,
                assessment["quality_status"],
                json.dumps(assessment, ensure_ascii=False),
                assessed_at,
            ))

        return self.get_assessment(
            article_id,
            content_hash,
            quality_version,
        )

    def get_summary(self) -> dict[str, Any]:

        with self._connect() as connection:

            total = connection.execute("""
                SELECT COUNT(*)
                FROM gdelt_article_quality_assessments
            """).fetchone()[0]

            rows = connection.execute("""
                SELECT quality_status, COUNT(*) AS total
                FROM gdelt_article_quality_assessments
                GROUP BY quality_status
                ORDER BY total DESC
            """).fetchall()

        return {
            "total_assessed": total,
            "by_status": [dict(row) for row in rows],
        }

    def get_articles_pending_assessment(
        self,
        limit: int = 100,
        quality_version: str | None = None,
    ) -> list[dict[str, Any]]:

        query = """
            SELECT
                c.article_id,
                c.title,
                c.extracted_text,
                c.fetch_status,
                c.fetched_at
            FROM gdelt_article_content c
            LEFT JOIN gdelt_article_quality_assessments q
                ON q.article_id = c.article_id
               AND q.quality_version = ?
               AND q.assessed_at >= c.fetched_at
            WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
              AND q.article_id IS NULL
            ORDER BY c.fetched_at, c.article_id
            LIMIT ?
        """

        with self._connect() as connection:
            rows = connection.execute(
                query,
                (
                    quality_version,
                    limit,
                ),
            ).fetchall()

        return [dict(row) for row in rows]
