import sqlite3
import uuid

from contextlib import closing

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GdeltHumanReviewRepository:
    """Persist append-only human operational review decisions."""

    ALLOWED_DECISIONS = {
        "APPROVED",
        "REJECTED",
        "DEFERRED",
    }

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_database(self):
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS gdelt_human_review_decisions (
                    decision_id TEXT PRIMARY KEY,
                    article_id INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    quality_version TEXT NOT NULL,
                    context_rule_version TEXT NOT NULL,
                    decision TEXT NOT NULL
                        CHECK (
                            decision IN (
                                'APPROVED',
                                'REJECTED',
                                'DEFERRED'
                            )
                        ),
                    review_reason TEXT NOT NULL,
                    reviewer_id TEXT,
                    reviewed_at TEXT NOT NULL,

                    FOREIGN KEY (article_id)
                        REFERENCES gdelt_source_articles(article_id)
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_human_review_article_history
                ON gdelt_human_review_decisions(
                    article_id,
                    reviewed_at DESC
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_human_review_fingerprint
                ON gdelt_human_review_decisions(
                    article_id,
                    content_hash,
                    quality_version,
                    context_rule_version,
                    reviewed_at DESC
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_human_review_decision
                ON gdelt_human_review_decisions(decision)
            """)

    def save_decision(
        self,
        article_id: int,
        content_hash: str,
        quality_version: str,
        context_rule_version: str,
        decision: str,
        review_reason: str,
        reviewer_id: str | None = None,
    ) -> dict[str, Any]:
        """Append a decision without overwriting previous decisions."""

        if not isinstance(article_id, int) or article_id <= 0:
            raise ValueError("A valid positive article_id is required.")

        if not content_hash or not content_hash.strip():
            raise ValueError("content_hash is required.")

        if not quality_version or not quality_version.strip():
            raise ValueError("quality_version is required.")

        if not context_rule_version or not context_rule_version.strip():
            raise ValueError("context_rule_version is required.")

        decision = decision.strip().upper()

        if decision not in self.ALLOWED_DECISIONS:
            raise ValueError(
                f"Invalid decision. Allowed values: "
                f"{sorted(self.ALLOWED_DECISIONS)}"
            )

        if not review_reason or not review_reason.strip():
            raise ValueError("A review reason is required.")

        if reviewer_id is not None and not reviewer_id.strip():
            reviewer_id = None

        decision_id = str(uuid.uuid4())
        reviewed_at = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")

            connection.execute("""
                INSERT INTO gdelt_human_review_decisions (
                    decision_id,
                    article_id,
                    content_hash,
                    quality_version,
                    context_rule_version,
                    decision,
                    review_reason,
                    reviewer_id,
                    reviewed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                decision_id,
                article_id,
                content_hash,
                quality_version,
                context_rule_version,
                decision,
                review_reason.strip(),
                reviewer_id,
                reviewed_at,
            ))

            row = connection.execute("""
                SELECT *
                FROM gdelt_human_review_decisions
                WHERE decision_id = ?
            """, (decision_id,)).fetchone()

        return dict(row)

    def get_decision_history(
        self,
        article_id: int,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Return all decision history for an article."""

        if article_id <= 0:
            raise ValueError("article_id must be positive.")

        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        with closing(self._connect()) as connection, connection:
            rows = connection.execute("""
                SELECT *
                FROM gdelt_human_review_decisions
                WHERE article_id = ?
                ORDER BY reviewed_at DESC, decision_id DESC
                LIMIT ? OFFSET ?
            """, (
                article_id,
                limit,
                offset,
            )).fetchall()

        return [dict(row) for row in rows]

    def get_latest_decision(
        self,
        article_id: int,
        content_hash: str,
        quality_version: str,
        context_rule_version: str,
    ) -> dict[str, Any] | None:
        """Return the latest decision for an exact article fingerprint."""

        if article_id <= 0:
            raise ValueError("article_id must be positive.")

        if not content_hash or not quality_version or not context_rule_version:
            raise ValueError("The complete article fingerprint is required.")

        with closing(self._connect()) as connection, connection:
            row = connection.execute("""
                SELECT *
                FROM gdelt_human_review_decisions
                WHERE article_id = ?
                  AND content_hash = ?
                  AND quality_version = ?
                  AND context_rule_version = ?
                ORDER BY reviewed_at DESC, decision_id DESC
                LIMIT 1
            """, (
                article_id,
                content_hash,
                quality_version,
                context_rule_version,
            )).fetchone()

        return dict(row) if row else None

