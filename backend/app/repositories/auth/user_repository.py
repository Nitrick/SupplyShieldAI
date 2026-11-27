import sqlite3
import uuid

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class DuplicateEmailError(ValueError):
    """Raised when an email address already exists."""


class UserRepository:
    """Persist authentication users in an isolated SQLite database."""

    ALLOWED_ROLES = {
        "ADMIN",
        "ANALYST",
        "DOMAIN_EXPERT",
    }

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")

        return connection

    @staticmethod
    def _normalize_email(email: str) -> str:
        if not isinstance(email, str):
            raise ValueError("A valid email address is required.")

        normalized = email.strip().lower()

        if (
            not normalized
            or "@" not in normalized
            or any(character.isspace() for character in normalized)
        ):
            raise ValueError("A valid email address is required.")

        return normalized

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None

        result = dict(row)
        result["is_active"] = bool(result["is_active"])

        return result

    def _initialize_database(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL
                        CHECK (
                            role IN (
                                'ADMIN',
                                'ANALYST',
                                'DOMAIN_EXPERT'
                            )
                        ),
                    is_active INTEGER NOT NULL DEFAULT 1
                        CHECK (is_active IN (0, 1)),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_login_at TEXT
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_users_role_active
                ON users(role, is_active)
            """)

    def create_user(
        self,
        email: str,
        password_hash: str,
        role: str,
        is_active: bool = True,
    ) -> dict[str, Any]:
        """Create a user using an already-hashed password."""

        normalized_email = self._normalize_email(email)

        if (
            not isinstance(password_hash, str)
            or not password_hash.strip()
        ):
            raise ValueError("A valid password hash is required.")

        if not password_hash.startswith("$argon2id$"):
            raise ValueError("Only Argon2id password hashes are accepted.")

        if not isinstance(role, str):
            raise ValueError("A valid user role is required.")

        normalized_role = role.strip().upper()

        if normalized_role not in self.ALLOWED_ROLES:
            raise ValueError(
                f"Invalid role. Allowed values: "
                f"{sorted(self.ALLOWED_ROLES)}"
            )

        if not isinstance(is_active, bool):
            raise ValueError("is_active must be a boolean.")

        user_id = str(uuid.uuid4())
        now = self._utc_now()

        try:
            with closing(self._connect()) as connection, connection:
                connection.execute("""
                    INSERT INTO users (
                        user_id,
                        email,
                        password_hash,
                        role,
                        is_active,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    user_id,
                    normalized_email,
                    password_hash,
                    normalized_role,
                    int(is_active),
                    now,
                    now,
                ))

                row = connection.execute("""
                    SELECT *
                    FROM users
                    WHERE user_id = ?
                """, (user_id,)).fetchone()

        except sqlite3.IntegrityError as exc:
            if "users.email" in str(exc).lower():
                raise DuplicateEmailError(
                    "A user with this email already exists."
                ) from exc

            raise

        result = self._to_dict(row)
        return result

    def get_user_by_email(
        self,
        email: str,
    ) -> dict[str, Any] | None:
        normalized_email = self._normalize_email(email)

        with closing(self._connect()) as connection:
            row = connection.execute("""
                SELECT *
                FROM users
                WHERE email = ?
            """, (normalized_email,)).fetchone()

        return self._to_dict(row)

    def get_user_by_id(
        self,
        user_id: str,
    ) -> dict[str, Any] | None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("A valid user ID is required.")

        with closing(self._connect()) as connection:
            row = connection.execute("""
                SELECT *
                FROM users
                WHERE user_id = ?
            """, (user_id.strip(),)).fetchone()

        return self._to_dict(row)

    def list_users(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            rows = connection.execute("""
                SELECT *
                FROM users
                ORDER BY email
            """).fetchall()

        return [self._to_dict(row) for row in rows]

    def update_last_login(self, user_id: str) -> bool:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("A valid user ID is required.")

        now = self._utc_now()

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("""
                UPDATE users
                SET last_login_at = ?,
                    updated_at = ?
                WHERE user_id = ?
            """, (now, now, user_id.strip()))

        return cursor.rowcount == 1

    def update_role(
        self,
        user_id: str,
        role: str,
    ) -> bool:
        if not isinstance(role, str):
            raise ValueError("A valid user role is required.")

        normalized_role = role.strip().upper()

        if normalized_role not in self.ALLOWED_ROLES:
            raise ValueError(
                f"Invalid role. Allowed values: "
                f"{sorted(self.ALLOWED_ROLES)}"
            )

        now = self._utc_now()

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("""
                UPDATE users
                SET role = ?,
                    updated_at = ?
                WHERE user_id = ?
            """, (
                normalized_role,
                now,
                user_id,
            ))

        return cursor.rowcount == 1

    def set_active(
        self,
        user_id: str,
        is_active: bool,
    ) -> bool:
        if not isinstance(is_active, bool):
            raise ValueError("is_active must be a boolean.")

        now = self._utc_now()

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("""
                UPDATE users
                SET is_active = ?,
                    updated_at = ?
                WHERE user_id = ?
            """, (
                int(is_active),
                now,
                user_id,
            ))

        return cursor.rowcount == 1
