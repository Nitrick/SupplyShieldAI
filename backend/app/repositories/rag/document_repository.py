
import sqlite3

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid5, NAMESPACE_URL


class DocumentRepository:

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize()

    def get_connection(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row

        connection.execute("PRAGMA foreign_keys = ON")

        return connection

    def initialize(self):
        with self.get_connection() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    content_type TEXT,
                    file_size INTEGER NOT NULL,
                    sha256 TEXT NOT NULL UNIQUE,
                    original_path TEXT NOT NULL,
                    extracted_path TEXT NOT NULL,
                    page_count INTEGER,
                    extraction_status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    page_number INTEGER,
                    character_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,

                    UNIQUE(document_id, chunk_index),

                    FOREIGN KEY(document_id)
                        REFERENCES documents(document_id)
                        ON DELETE CASCADE
                )
            """)

    def create(self, document: dict[str, Any]):
        columns = ", ".join(document.keys())

        placeholders = ", ".join(
            ["?"] * len(document)
        )

        query = (
            f"INSERT INTO documents ({columns}) "
            f"VALUES ({placeholders})"
        )

        with self.get_connection() as connection:
            connection.execute(
                query,
                tuple(document.values()),
            )

    def get_by_hash(self, sha256: str):
        with self.get_connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM documents
                WHERE sha256 = ?
                """,
                (sha256,),
            ).fetchone()

        return dict(row) if row else None

    def get_by_id(self, document_id: str):
        with self.get_connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM documents
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()

        return dict(row) if row else None

    def list_all(self):
        with self.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM documents
                ORDER BY created_at DESC
                """
            ).fetchall()

        return [dict(row) for row in rows]

    def replace_chunks(
        self,
        document_id: str,
        chunks: list[dict],
    ):
        with self.get_connection() as connection:

            document = connection.execute(
                """
                SELECT document_id
                FROM documents
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()

            if document is None:
                raise ValueError("Document not found.")

            connection.execute(
                """
                DELETE FROM document_chunks
                WHERE document_id = ?
                """,
                (document_id,),
            )

            created_at = datetime.now(
                timezone.utc
            ).isoformat()

            records = []

            for chunk in chunks:
                chunk_id = str(
                    uuid5(
                        NAMESPACE_URL,
                        (
                            f"supplyshield:{document_id}:"
                            f"{chunk['chunk_index']}:"
                            f"{chunk['content']}"
                        ),
                    )
                )

                records.append((
                    chunk_id,
                    document_id,
                    chunk["chunk_index"],
                    chunk["content"],
                    chunk["page_number"],
                    chunk["character_count"],
                    created_at,
                ))

            connection.executemany(
                """
                INSERT INTO document_chunks (
                    chunk_id,
                    document_id,
                    chunk_index,
                    content,
                    page_number,
                    character_count,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                records,
            )

    def list_chunks(self, document_id: str):
        with self.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM document_chunks
                WHERE document_id = ?
                ORDER BY chunk_index
                """,
                (document_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    def count_chunks(self, document_id: str):
        with self.get_connection() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM document_chunks
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()

        return row["total"]
