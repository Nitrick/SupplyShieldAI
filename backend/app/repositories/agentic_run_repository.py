import json
import sqlite3
from pathlib import Path

from app.schemas.agentic import AgentRunResponse


class AgentRunRepository:
    """Persist agent execution traces without storing secrets or documents."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connection(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_runs (
                    run_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def save(self, run: AgentRunResponse) -> AgentRunResponse:
        payload = run.model_dump_json()

        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO agent_runs (
                    run_id,
                    payload,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    payload = excluded.payload,
                    updated_at = excluded.updated_at
                """,
                (
                    run.run_id,
                    payload,
                    run.created_at.isoformat(),
                    run.updated_at.isoformat(),
                ),
            )

        return run

    def get(self, run_id: str) -> AgentRunResponse | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT payload
                FROM agent_runs
                WHERE run_id = ?
                """,
                (run_id,),
            ).fetchone()

        if row is None:
            return None

        return AgentRunResponse.model_validate(
            json.loads(row["payload"])
        )

    def list(self) -> list[AgentRunResponse]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT payload
                FROM agent_runs
                ORDER BY created_at DESC
                """
            ).fetchall()

        return [
            AgentRunResponse.model_validate(json.loads(row["payload"]))
            for row in rows
        ]

    def delete(self, run_id: str) -> bool:
        """Remove one persisted trace and report whether it existed."""
        with self._connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM agent_runs
                WHERE run_id = ?
                """,
                (run_id,),
            )

        return cursor.rowcount > 0
