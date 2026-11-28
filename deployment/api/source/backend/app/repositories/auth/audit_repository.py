import json
import sqlite3
import uuid

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AuthAuditRepository:
    """Persist administrator identity and authorization changes."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize_database(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS auth_audit_events (
                    event_id TEXT PRIMARY KEY,
                    actor_user_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_user_id TEXT,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_auth_audit_created_at
                ON auth_audit_events(created_at)
            """)

    def record(
        self,
        *,
        actor_user_id: str,
        action: str,
        target_user_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = {
            "event_id": str(uuid.uuid4()),
            "actor_user_id": actor_user_id,
            "action": action,
            "target_user_id": target_user_id,
            "details": details or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        with closing(self._connect()) as connection, connection:
            connection.execute("""
                INSERT INTO auth_audit_events (
                    event_id,
                    actor_user_id,
                    action,
                    target_user_id,
                    details_json,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                event["event_id"],
                event["actor_user_id"],
                event["action"],
                event["target_user_id"],
                json.dumps(event["details"], sort_keys=True),
                event["created_at"],
            ))

        return event

    def list_events(self, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 500))

        with closing(self._connect()) as connection:
            rows = connection.execute("""
                SELECT event_id, actor_user_id, action, target_user_id,
                       details_json, created_at
                FROM auth_audit_events
                ORDER BY created_at DESC
                LIMIT ?
            """, (safe_limit,)).fetchall()

        events = []
        for row in rows:
            event = dict(row)
            event["details"] = json.loads(event.pop("details_json"))
            events.append(event)

        return events
