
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

            # Backward-compatible migration: add quality-gate provenance.
            with self._connect() as migration_connection:
                columns = {
                    row["name"]
                    for row in migration_connection.execute(
                        "PRAGMA table_info(gdelt_article_context)"
                    ).fetchall()
                }

                migrations = {
                    "eligibility_status": (
                        "TEXT NOT NULL DEFAULT 'NOT_VALIDATED'"
                    ),
                    "quality_status": "TEXT",
                    "quality_version": "TEXT",
                    "quality_assessed_at": "TEXT",
                    "eligibility_reason": "TEXT",
                }

                for column_name, column_definition in migrations.items():
                    if column_name not in columns:
                        migration_connection.execute(
                            f"""
                            ALTER TABLE gdelt_article_context
                            ADD COLUMN {column_name} {column_definition}
                            """
                        )

                # Backfill existing assessments using the current quality result.
                migration_connection.execute("""
                    UPDATE gdelt_article_context
                    SET
                        quality_status = (
                            SELECT q.quality_status
                            FROM gdelt_article_quality_assessments q
                            JOIN gdelt_article_content c
                                ON c.article_id = q.article_id
                            WHERE q.article_id =
                                gdelt_article_context.article_id
                              AND q.quality_version =
                                'GDELT-CONTENT-QUALITY-1.2'
                              AND q.assessed_at >= c.fetched_at
                              AND q.assessed_at <= gdelt_article_context.assessed_at
                            ORDER BY q.assessed_at DESC
                            LIMIT 1
                        ),
                        quality_version = (
                            SELECT q.quality_version
                            FROM gdelt_article_quality_assessments q
                            JOIN gdelt_article_content c
                                ON c.article_id = q.article_id
                            WHERE q.article_id =
                                gdelt_article_context.article_id
                              AND q.quality_version =
                                'GDELT-CONTENT-QUALITY-1.2'
                              AND q.assessed_at >= c.fetched_at
                              AND q.assessed_at <= gdelt_article_context.assessed_at
                            ORDER BY q.assessed_at DESC
                            LIMIT 1
                        ),
                        quality_assessed_at = (
                            SELECT q.assessed_at
                            FROM gdelt_article_quality_assessments q
                            JOIN gdelt_article_content c
                                ON c.article_id = q.article_id
                            WHERE q.article_id =
                                gdelt_article_context.article_id
                              AND q.quality_version =
                                'GDELT-CONTENT-QUALITY-1.2'
                              AND q.assessed_at >= c.fetched_at
                              AND q.assessed_at <= gdelt_article_context.assessed_at
                            ORDER BY q.assessed_at DESC
                            LIMIT 1
                        )
                """)

                migration_connection.execute("""
                    UPDATE gdelt_article_context
                    SET
                        eligibility_status = CASE
                            WHEN quality_status = 'ACCEPTABLE'
                                THEN 'ELIGIBLE'
                            WHEN quality_status IS NOT NULL
                                THEN 'INVALIDATED_BY_QUALITY_GATE'
                            ELSE 'NOT_VALIDATED'
                        END,
                        eligibility_reason = CASE
                            WHEN quality_status = 'ACCEPTABLE'
                                THEN 'Current content quality assessment is acceptable.'
                            WHEN quality_status IS NOT NULL
                                THEN 'Content did not pass the current quality gate.'
                            ELSE 'No current quality assessment is available.'
                        END
                """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_article_context_status
                ON gdelt_article_context(context_status)
            """)

    def get_articles_for_analysis(
        self,
        limit=100,
        quality_version="GDELT-CONTENT-QUALITY-1.2",
    ):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT
                    c.article_id,
                    c.fetch_status,
                    c.title,
                    c.extracted_text
                FROM gdelt_article_content c

                INNER JOIN gdelt_article_quality_assessments q
                    ON q.article_id = c.article_id
                AND q.quality_version = ?
                AND q.assessed_at >= c.fetched_at
                AND q.assessed_at = (
                        SELECT MAX(q2.assessed_at)
                        FROM gdelt_article_quality_assessments q2
                        WHERE q2.article_id = c.article_id
                        AND q2.quality_version = ?
                        AND q2.assessed_at >= c.fetched_at
                )

                LEFT JOIN gdelt_article_context x
                    ON x.article_id = c.article_id

                WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
                AND q.quality_status = 'ACCEPTABLE'
                AND (
                        x.article_id IS NULL
                        OR x.eligibility_status != 'ELIGIBLE'
                        OR x.rule_version != ?
                        OR x.quality_version != ?
                        OR x.quality_assessed_at < q.assessed_at
                        OR x.assessed_at < q.assessed_at
                )

                ORDER BY c.article_id
                LIMIT ?
            """, (
                quality_version,
                quality_version,
                self.RULE_VERSION,
                quality_version,
                limit,
            )).fetchall()

        return [dict(row) for row in rows]

    def get_articles_by_ids(
        self,
        article_ids,
        quality_version="GDELT-CONTENT-QUALITY-1.2",
    ):
        if not article_ids:
            return []

        placeholders = ",".join("?" for _ in article_ids)

        sql = f"""
            SELECT
                c.article_id,
                c.fetch_status,
                c.title,
                c.extracted_text
            FROM gdelt_article_content c
            INNER JOIN gdelt_article_quality_assessments q
                ON q.article_id = c.article_id
                AND q.quality_version = ?
                AND q.assessed_at >= c.fetched_at
                AND q.assessed_at = (
                    SELECT MAX(q2.assessed_at)
                    FROM gdelt_article_quality_assessments q2
                    WHERE q2.article_id = c.article_id
                    AND q2.quality_version = ?
                    AND q2.assessed_at >= c.fetched_at
                )
            WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
                AND q.quality_status = 'ACCEPTABLE'
                AND c.article_id IN ({placeholders})
            ORDER BY c.article_id
        """

        params = (
            quality_version,
            quality_version,
            *article_ids,
        )

        with self._connect() as connection:
            rows = connection.execute(sql, params).fetchall()

        return [dict(row) for row in rows]

    def save_assessments(self, assessments, quality_version: str):
        assessed_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            for item in assessments:
                quality = connection.execute("""
                SELECT
                    q.quality_status,
                    q.quality_version,
                    q.assessed_at
                FROM gdelt_article_quality_assessments q
                JOIN gdelt_article_content c
                    ON c.article_id = q.article_id
                WHERE q.article_id = ?
                AND q.quality_version = ?
                AND q.assessed_at >= c.fetched_at
                ORDER BY q.assessed_at DESC
                LIMIT 1
                """, (
                    item["article_id"],
                    quality_version,
                )).fetchone()

                if quality is None or quality["quality_status"] != "ACCEPTABLE":
                    raise ValueError(
                        f"Article {item['article_id']} failed the current "
                        "content quality gate. Context assessment cannot be saved."
                    )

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
                    ON CONFLICT(article_id) DO UPDATE SET
                        context_status = excluded.context_status,
                        supply_chain_score = excluded.supply_chain_score,
                        disruption_score = excluded.disruption_score,
                        evidence_json = excluded.evidence_json,
                        reason = excluded.reason,
                        rule_version = excluded.rule_version,
                        assessed_at = excluded.assessed_at,
                        eligibility_status = excluded.eligibility_status,
                        quality_status = excluded.quality_status,
                        quality_version = excluded.quality_version,
                        quality_assessed_at = excluded.quality_assessed_at,
                        eligibility_reason = excluded.eligibility_reason
                """, (
                    item["article_id"],
                    item["context_status"],
                    item["supply_chain_score"],
                    item["disruption_score"],
                    json.dumps(item["evidence"], ensure_ascii=False),
                    item["reason"],
                    self.RULE_VERSION,
                    assessed_at,
                    "ELIGIBLE",
                    quality["quality_status"],
                    quality["quality_version"],
                    quality["assessed_at"],
                    "Current content quality assessment is acceptable.",
                ))

        return len(assessments)

    def get_summary(self):
        with self._connect() as connection:
            context_rows = connection.execute("""
                SELECT context_status, COUNT(*) AS total
                FROM gdelt_article_context
                GROUP BY context_status
                ORDER BY total DESC
            """).fetchall()

            eligibility_rows = connection.execute("""
                SELECT eligibility_status, COUNT(*) AS total
                FROM gdelt_article_context
                GROUP BY eligibility_status
                ORDER BY total DESC
            """).fetchall()

            total = connection.execute("""
                SELECT COUNT(*) FROM gdelt_article_context
            """).fetchone()[0]

            eligible = connection.execute("""
                SELECT COUNT(*)
                FROM gdelt_article_context
                WHERE eligibility_status = 'ELIGIBLE'
            """).fetchone()[0]

        return {
            "total_assessed": total,
            "eligible_assessments": eligible,
            "invalidated_assessments": total - eligible,
            "by_status": [dict(row) for row in context_rows],
            "by_eligibility": [dict(row) for row in eligibility_rows],
            "rule_version": self.RULE_VERSION,
        }

    def get_articles_count(self, status=None):
        query = """
            SELECT COUNT(*)
            FROM gdelt_article_context x
        """

        parameters = []

        if status:
            query += " WHERE x.context_status = ?"
            parameters.append(status)

        with self._connect() as connection:
            total = connection.execute(
                query,
                parameters
            ).fetchone()[0]

        return total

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
                x.assessed_at,
                x.eligibility_status,
                x.quality_status,
                x.quality_version,
                x.quality_assessed_at,
                x.eligibility_reason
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

    def _get_current_incident_candidates(
        self,
        quality_version: str,
        article_id: int | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        query = """
            SELECT DISTINCT
                c.article_id,
                x.context_status,
                x.eligibility_status,
                x.rule_version,
                x.assessed_at AS context_assessed_at,
                x.quality_version,
                x.quality_assessed_at
            FROM gdelt_article_content c
            INNER JOIN gdelt_article_context x
                ON x.article_id = c.article_id
            INNER JOIN gdelt_article_quality_assessments q
                ON q.article_id = c.article_id
               AND q.quality_version = ?
               AND q.quality_status = 'ACCEPTABLE'
               AND q.assessed_at >= c.fetched_at
               AND q.assessed_at = (
                    SELECT MAX(q2.assessed_at)
                    FROM gdelt_article_quality_assessments q2
                    WHERE q2.article_id = c.article_id
                      AND q2.quality_version = ?
                      AND q2.assessed_at >= c.fetched_at
               )
            WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
              AND x.context_status = 'POTENTIAL_SUPPLY_CHAIN_RELEVANCE'
              AND x.eligibility_status = 'ELIGIBLE'
              AND x.rule_version = ?
              AND x.quality_status = 'ACCEPTABLE'
              AND x.quality_version = q.quality_version
              AND x.quality_assessed_at = q.assessed_at
              AND x.assessed_at >= q.assessed_at
        """

        parameters = [
            quality_version,
            quality_version,
            self.RULE_VERSION,
        ]

        if article_id is not None:
            query += " AND c.article_id = ?"
            parameters.append(article_id)

        query += """
            ORDER BY c.article_id
            LIMIT ? OFFSET ?
        """
        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [dict(row) for row in rows]


    def get_incident_candidates(
        self,
        quality_version: str,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        """
        Return paginated, currently eligible incident candidates.

        Uses the canonical eligibility query. Does not recalculate
        content quality or context analysis.
        """
        if not quality_version:
            raise ValueError("A current quality version is required.")

        return self._get_current_incident_candidates(
            quality_version=quality_version,
            limit=limit,
            offset=offset,
        )

    def get_incident_candidate_count(
        self,
        quality_version: str,
    ) -> int:
        """
        Count current, quality-accepted, positively classified
        supply-chain disruption candidates.
        """

        if not quality_version:
            raise ValueError(
                "A current quality version is required."
            )

        query = """
            SELECT COUNT(DISTINCT c.article_id)
            FROM gdelt_article_content c
            INNER JOIN gdelt_article_context x
                ON x.article_id = c.article_id
            INNER JOIN gdelt_article_quality_assessments q
                ON q.article_id = c.article_id
               AND q.quality_version = ?
               AND q.quality_status = 'ACCEPTABLE'
               AND q.assessed_at >= c.fetched_at
               AND q.assessed_at = (
                    SELECT MAX(q2.assessed_at)
                    FROM gdelt_article_quality_assessments q2
                    WHERE q2.article_id = c.article_id
                      AND q2.quality_version = ?
                      AND q2.assessed_at >= c.fetched_at
               )
            WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
              AND x.context_status = 'POTENTIAL_SUPPLY_CHAIN_RELEVANCE'
              AND x.eligibility_status = 'ELIGIBLE'
              AND x.rule_version = ?
              AND x.quality_status = 'ACCEPTABLE'
              AND x.quality_version = q.quality_version
              AND x.quality_assessed_at = q.assessed_at
              AND x.assessed_at >= q.assessed_at
        """

        with self._connect() as connection:
            row = connection.execute(
                query,
                (
                    quality_version,
                    quality_version,
                    self.RULE_VERSION,
                ),
            ).fetchone()

        return int(row[0] or 0)

    def get_incident_candidate(
        self,
        article_id: int,
        quality_version: str,
    ) -> dict | None:
        candidates = self._get_current_incident_candidates(
            quality_version=quality_version,
            article_id=article_id,
            limit=1,
        )
        return candidates[0] if candidates else None

    def get_incident_candidate_ids(
        self,
        quality_version: str,
        limit: int = 100,
    ) -> list[int]:
        candidates = self._get_current_incident_candidates(
            quality_version=quality_version,
            limit=limit,
        )
        return [item["article_id"] for item in candidates]
