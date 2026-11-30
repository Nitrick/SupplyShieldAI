
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ProviderConfigRepository:
    """Store encrypted AI provider configuration per authenticated user."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize_database(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS user_provider_configs (
                    user_id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL
                        CHECK (provider IN (
                            'workspace',
                            'openai',
                            'anthropic',
                            'openrouter'
                        )),
                    model TEXT NOT NULL,
                    encrypted_api_key TEXT,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id)
                        REFERENCES users(user_id)
                        ON DELETE CASCADE
                )
            """)

    def get_config(self, user_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute("""
                SELECT user_id, provider, model,
                       encrypted_api_key, updated_at
                FROM user_provider_configs
                WHERE user_id = ?
            """, (user_id,)).fetchone()

        return dict(row) if row else None

    def save_config(
        self,
        user_id: str,
        provider: str,
        model: str,
        encrypted_api_key: str | None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute("""
                INSERT INTO user_provider_configs (
                    user_id,
                    provider,
                    model,
                    encrypted_api_key,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    provider = excluded.provider,
                    model = excluded.model,
                    encrypted_api_key = COALESCE(
                        excluded.encrypted_api_key,
                        user_provider_configs.encrypted_api_key
                    ),
                    updated_at = excluded.updated_at
            """, (
                user_id,
                provider,
                model,
                encrypted_api_key,
                now,
            ))

        return self.get_config(user_id)
