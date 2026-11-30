
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ProviderConfigRepository:
    """Store encrypted AI provider configuration per authenticated user."""

    TABLE_NAME = "user_provider_configs"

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
        with closing(self._connect()) as connection:
            existing = connection.execute("""
                SELECT sql
                FROM sqlite_master
                WHERE type = 'table' AND name = ?
            """, (self.TABLE_NAME,)).fetchone()

            if not existing:
                self._create_table(connection)
                connection.commit()
                return

            table_sql = " ".join((existing["sql"] or "").upper().split())

            if "CHECK (PROVIDER IN" in table_sql:
                self._migrate_limited_provider_table(connection)
                return

            columns = {
                row["name"]
                for row in connection.execute(
                    f"PRAGMA table_info({self.TABLE_NAME})"
                ).fetchall()
            }

            if "provider_name" not in columns:
                connection.execute("""
                    ALTER TABLE user_provider_configs
                    ADD COLUMN provider_name TEXT NOT NULL DEFAULT ''
                """)

            if "protocol" not in columns:
                connection.execute("""
                    ALTER TABLE user_provider_configs
                    ADD COLUMN protocol TEXT NOT NULL
                        DEFAULT 'openai_compatible'
                """)

            if "endpoint_url" not in columns:
                connection.execute("""
                    ALTER TABLE user_provider_configs
                    ADD COLUMN endpoint_url TEXT
                """)

            connection.commit()

    def _create_table(
        self,
        connection: sqlite3.Connection,
        table_name: str = TABLE_NAME,
    ) -> None:
        if table_name != self.TABLE_NAME:
            raise ValueError("Unexpected provider configuration table name.")

        connection.execute("""
            CREATE TABLE IF NOT EXISTS user_provider_configs (
                user_id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                provider_name TEXT NOT NULL DEFAULT '',
                protocol TEXT NOT NULL DEFAULT 'openai_compatible',
                model TEXT NOT NULL,
                endpoint_url TEXT,
                encrypted_api_key TEXT,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id)
                    REFERENCES users(user_id)
                    ON DELETE CASCADE
            )
        """)

    def _migrate_limited_provider_table(
        self,
        connection: sqlite3.Connection,
    ) -> None:
        """Remove the legacy provider CHECK constraint without losing keys."""

        connection.execute("PRAGMA foreign_keys = OFF")
        try:
            connection.execute("BEGIN")
            connection.execute("""
                ALTER TABLE user_provider_configs
                RENAME TO user_provider_configs_legacy
            """)
            self._create_table(connection)
            connection.execute("""
                INSERT INTO user_provider_configs (
                    user_id,
                    provider,
                    provider_name,
                    protocol,
                    model,
                    endpoint_url,
                    encrypted_api_key,
                    updated_at
                )
                SELECT
                    user_id,
                    provider,
                    provider,
                    CASE lower(provider)
                        WHEN 'anthropic' THEN 'anthropic_messages'
                        WHEN 'gemini' THEN 'gemini_generate_content'
                        ELSE 'openai_compatible'
                    END,
                    model,
                    NULL,
                    encrypted_api_key,
                    updated_at
                FROM user_provider_configs_legacy
            """)
            connection.execute(
                "DROP TABLE user_provider_configs_legacy"
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.execute("PRAGMA foreign_keys = ON")

    def get_config(self, user_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute("""
                SELECT user_id, provider, provider_name, protocol, model,
                       endpoint_url, encrypted_api_key, updated_at
                FROM user_provider_configs
                WHERE user_id = ?
            """, (user_id,)).fetchone()

        return dict(row) if row else None

    def save_config(
        self,
        user_id: str,
        provider: str,
        provider_name: str,
        protocol: str,
        model: str,
        endpoint_url: str | None,
        encrypted_api_key: str | None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute("""
                INSERT INTO user_provider_configs (
                    user_id,
                    provider,
                    provider_name,
                    protocol,
                    model,
                    endpoint_url,
                    encrypted_api_key,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    provider = excluded.provider,
                    provider_name = excluded.provider_name,
                    protocol = excluded.protocol,
                    model = excluded.model,
                    endpoint_url = excluded.endpoint_url,
                    encrypted_api_key = COALESCE(
                        excluded.encrypted_api_key,
                        user_provider_configs.encrypted_api_key
                    ),
                    updated_at = excluded.updated_at
            """, (
                user_id,
                provider,
                provider_name,
                protocol,
                model,
                endpoint_url,
                encrypted_api_key,
                now,
            ))

        return self.get_config(user_id)
