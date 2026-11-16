
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GdeltClassificationRepository:
    """Persists rule-based classifications separately from raw GDELT events."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS gdelt_event_classifications (
                    event_id TEXT PRIMARY KEY,
                    event_code TEXT NOT NULL,
                    category TEXT NOT NULL,
                    classification TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    rule_version TEXT NOT NULL,
                    classified_at TEXT NOT NULL,
                    FOREIGN KEY (event_id)
                        REFERENCES gdelt_events(event_id)
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_classification_status
                ON gdelt_event_classifications(classification)
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_gdelt_classification_code
                ON gdelt_event_classifications(event_code)
                """
            )

    def get_events_for_classification(self) -> list[dict[str, Any]]:
        """Return stored events and their event codes."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT event_id, event_code
                FROM gdelt_events
                ORDER BY event_id
                """
            ).fetchall()

        return [dict(row) for row in rows]

    def save_classifications(
        self,
        classifications: list[dict[str, Any]],
    ) -> int:
        """Insert or update classifications in a single transaction."""

        if not classifications:
            return 0

        classified_at = datetime.now(timezone.utc).isoformat()

        values = [
            (
                item["event_id"],
                item["event_code"],
                item["category"],
                item["classification"],
                item["reason"],
                item["rule_version"],
                classified_at,
            )
            for item in classifications
        ]

        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO gdelt_event_classifications (
                    event_id,
                    event_code,
                    category,
                    classification,
                    reason,
                    rule_version,
                    classified_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    event_code = excluded.event_code,
                    category = excluded.category,
                    classification = excluded.classification,
                    reason = excluded.reason,
                    rule_version = excluded.rule_version,
                    classified_at = excluded.classified_at
                """,
                values,
            )

        return len(values)

    def get_classification_summary(self) -> dict[str, Any]:
        """Return classification counts and event-code breakdown."""

        with self._connect() as connection:
            total = connection.execute(
                """
                SELECT COUNT(*)
                FROM gdelt_event_classifications
                """
            ).fetchone()[0]

            by_classification = connection.execute(
                """
                SELECT classification, COUNT(*) AS total
                FROM gdelt_event_classifications
                GROUP BY classification
                ORDER BY total DESC
                """
            ).fetchall()

            by_event_code = connection.execute(
                """
                SELECT
                    event_code,
                    classification,
                    COUNT(*) AS total
                FROM gdelt_event_classifications
                GROUP BY event_code, classification
                ORDER BY event_code, classification
                """
            ).fetchall()

        return {
            "total_classified_events": total,
            "by_classification": [
                dict(row) for row in by_classification
            ],
            "by_event_code": [
                dict(row) for row in by_event_code
            ],
        }
