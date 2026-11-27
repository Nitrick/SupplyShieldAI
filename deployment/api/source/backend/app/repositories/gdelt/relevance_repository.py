
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GdeltRelevanceRepository:
    """Persists article-level relevance assessments."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS gdelt_article_relevance (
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
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_article_relevance_status
                ON gdelt_article_relevance(relevance_status)
                """
            )

    def get_articles_for_assessment(self) -> list[dict[str, Any]]:
        query = """
            SELECT
                a.article_id,
                COUNT(DISTINCT e.event_id) AS total_events,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'POTENTIAL_SIGNAL'
                    THEN e.event_id
                END) AS potential_signal_events,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'NEEDS_REVIEW'
                    THEN e.event_id
                END) AS needs_review_events,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'IRRELEVANT'
                    THEN e.event_id
                END) AS out_of_scope_events,

                GROUP_CONCAT(DISTINCT e.event_code) AS event_codes

            FROM gdelt_source_articles a

            INNER JOIN gdelt_event_articles ea
                ON ea.article_id = a.article_id

            INNER JOIN gdelt_events e
                ON e.event_id = ea.event_id

            LEFT JOIN gdelt_event_classifications c
                ON c.event_id = e.event_id

            GROUP BY a.article_id
            ORDER BY a.article_id
        """

        with self._connect() as connection:
            rows = connection.execute(query).fetchall()

        return [dict(row) for row in rows]

    def save_assessments(
        self,
        assessments: list[dict[str, Any]],
    ) -> int:
        if not assessments:
            return 0

        assessed_at = datetime.now(timezone.utc).isoformat()

        values = [
            (
                item["article_id"],
                item["relevance_status"],
                item["reason"],
                item["supporting_event_count"],
                item["insufficient_event_count"],
                item["out_of_scope_event_count"],
                item["evidence_basis"],
                item["rule_version"],
                assessed_at,
            )
            for item in assessments
        ]

        with self._connect() as connection:
            connection.executemany(
                """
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

                ON CONFLICT(article_id) DO UPDATE SET
                    relevance_status = excluded.relevance_status,
                    reason = excluded.reason,
                    supporting_event_count =
                        excluded.supporting_event_count,
                    insufficient_event_count =
                        excluded.insufficient_event_count,
                    out_of_scope_event_count =
                        excluded.out_of_scope_event_count,
                    evidence_basis = excluded.evidence_basis,
                    rule_version = excluded.rule_version,
                    assessed_at = excluded.assessed_at
                """,
                values,
            )

        return len(values)

    def get_summary(self) -> dict[str, Any]:
        with self._connect() as connection:
            total = connection.execute(
                """
                SELECT COUNT(*)
                FROM gdelt_article_relevance
                """
            ).fetchone()[0]

            statuses = connection.execute(
                """
                SELECT
                    relevance_status,
                    COUNT(*) AS total
                FROM gdelt_article_relevance
                GROUP BY relevance_status
                ORDER BY total DESC
                """
            ).fetchall()

            versions = connection.execute(
                """
                SELECT
                    rule_version,
                    COUNT(*) AS total
                FROM gdelt_article_relevance
                GROUP BY rule_version
                """
            ).fetchall()

        return {
            "total_assessed_articles": total,
            "by_status": [dict(row) for row in statuses],
            "by_rule_version": [dict(row) for row in versions],
        }

    def get_assessed_articles(
        self,
        limit: int = 100,
        offset: int = 0,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT
                a.article_id,
                a.canonical_url,
                a.source_domain,
                r.relevance_status,
                r.reason,
                r.supporting_event_count,
                r.insufficient_event_count,
                r.out_of_scope_event_count,
                r.evidence_basis,
                r.rule_version,
                r.assessed_at
            FROM gdelt_article_relevance r
            INNER JOIN gdelt_source_articles a
                ON a.article_id = r.article_id
        """

        parameters: list[Any] = []

        if status:
            query += " WHERE r.relevance_status = ?"
            parameters.append(status)

        query += """
            ORDER BY
                r.supporting_event_count DESC,
                r.insufficient_event_count DESC,
                a.article_id
            LIMIT ? OFFSET ?
        """

        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()

        return [dict(row) for row in rows]

    def count_assessed_articles(
        self,
        status: str | None = None,
    ) -> int:
        query = """
            SELECT COUNT(*)
            FROM gdelt_article_relevance
        """

        parameters: list[Any] = []

        if status:
            query += " WHERE relevance_status = ?"
            parameters.append(status)

        with self._connect() as connection:
            return connection.execute(
                query,
                parameters,
            ).fetchone()[0]
