
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class GdeltContextAnalysisRepository:
    RULE_VERSION = "GDELT-CONTEXT-2.0"

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self._ensure_schema()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _ensure_schema(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS gdelt_article_context (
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

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_article_context_status
                ON gdelt_article_context(context_status)
            """)

    def get_articles_for_analysis(self, limit=100):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT
                    c.article_id,
                    c.fetch_status,
                    c.title,
                    c.extracted_text
                FROM gdelt_article_content c
                LEFT JOIN gdelt_article_context x
                    ON x.article_id = c.article_id
                WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
                  AND x.article_id IS NULL
                ORDER BY c.article_id
                LIMIT ?
            """, (limit,)).fetchall()

        return [dict(row) for row in rows]

    def save_assessments(self, assessments):
        assessed_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            connection.executemany("""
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
                ON CONFLICT(article_id) DO UPDATE SET
                    context_status = excluded.context_status,
                    supply_chain_score = excluded.supply_chain_score,
                    disruption_score = excluded.disruption_score,
                    evidence_json = excluded.evidence_json,
                    reason = excluded.reason,
                    rule_version = excluded.rule_version,
                    assessed_at = excluded.assessed_at
            """, [
                (
                    item["article_id"],
                    item["context_status"],
                    item["supply_chain_score"],
                    item["disruption_score"],
                    json.dumps(item["evidence"], ensure_ascii=False),
                    item["reason"],
                    self.RULE_VERSION,
                    assessed_at,
                )
                for item in assessments
            ])

        return len(assessments)

    def get_summary(self):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT context_status, COUNT(*) AS total
                FROM gdelt_article_context
                GROUP BY context_status
                ORDER BY total DESC
            """).fetchall()

            total = connection.execute("""
                SELECT COUNT(*) FROM gdelt_article_context
            """).fetchone()[0]

        return {
            "total_assessed": total,
            "by_status": [dict(row) for row in rows],
            "rule_version": self.RULE_VERSION,
        }

    def get_articles(self, limit=100, offset=0, status=None):
        query = """
            SELECT
                a.article_id,
                a.canonical_url,
                c.title,
                x.context_status,
                x.supply_chain_score,
                x.disruption_score,
                x.evidence_json,
                x.reason,
                x.rule_version,
                x.assessed_at
            FROM gdelt_article_context x
            JOIN gdelt_source_articles a
                ON a.article_id = x.article_id
            JOIN gdelt_article_content c
                ON c.article_id = x.article_id
        """

        parameters = []

        if status:
            query += " WHERE x.context_status = ?"
            parameters.append(status)

        query += """
            ORDER BY
                x.supply_chain_score DESC,
                x.disruption_score DESC,
                x.article_id
            LIMIT ? OFFSET ?
        """

        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()

        results = []

        for row in rows:
            item = dict(row)
            item["evidence"] = json.loads(item.pop("evidence_json"))
            results.append(item)

        return results
