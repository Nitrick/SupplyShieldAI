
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
                    index_status TEXT NOT NULL DEFAULT 'PENDING',
                    created_at TEXT NOT NULL
                )
            """)

            # Backward-compatible migration for existing databases.
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(documents)"
                ).fetchall()
            }

            if "index_status" not in columns:
                connection.execute("""
                    ALTER TABLE documents
                    ADD COLUMN index_status TEXT NOT NULL
                    DEFAULT 'PENDING'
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

    def update_index_status(
        self,
        document_id: str,
        status: str,
    ):
        allowed_statuses = {
            "PENDING",
            "INDEXING",
            "INDEXED",
            "FAILED",
        }

        if status not in allowed_statuses:
            raise ValueError("Invalid indexing status.")

        with self.get_connection() as connection:
            cursor = connection.execute(
                """
                UPDATE documents
                SET index_status = ?
                WHERE document_id = ?
                """,
                (status, document_id),
            )

            if cursor.rowcount == 0:
                raise ValueError("Document not found.")

    def list_indexed_document_ids(self) -> list[str]:
        with self.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT document_id
                FROM documents
                WHERE index_status = 'INDEXED'
                """
            ).fetchall()

        return [row["document_id"] for row in rows]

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

            connection.execute(
                """
                UPDATE documents
                SET index_status = 'PENDING'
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

    def list_chunk_ids(self, document_id: str) -> list[str]:
        with self.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT chunk_id
                FROM document_chunks
                WHERE document_id = ?
                ORDER BY chunk_index
                """,
                (document_id,),
            ).fetchall()

        return [row["chunk_id"] for row in rows]

    def list_indexed_documents_with_chunks(self) -> list[dict[str, Any]]:
        """
        Return every indexed document, including documents without chunks.

        All chunks are returned in ascending chunk-index order.
        This method supports complete evidence inspection rather than
        similarity-based retrieval.
        """
        with self.get_connection() as connection:
            rows = connection.execute(
                """
                SELECT
                    d.document_id,
                    d.filename,
                    d.index_status,
                    c.chunk_id,
                    c.chunk_index,
                    c.content,
                    c.page_number
                FROM documents AS d
                LEFT JOIN document_chunks AS c
                    ON c.document_id = d.document_id
                WHERE d.index_status = 'INDEXED'
                ORDER BY d.document_id, c.chunk_index
                """
            ).fetchall()

        documents_by_id: dict[str, dict[str, Any]] = {}

        for row in rows:
            document_id = row["document_id"]

            if document_id not in documents_by_id:
                documents_by_id[document_id] = {
                    "document_id": document_id,
                    "filename": row["filename"],
                    "index_status": row["index_status"],
                    "chunks": [],
                }

            if row["chunk_id"] is not None:
                documents_by_id[document_id]["chunks"].append({
                    "document_id": document_id,
                    "chunk_id": row["chunk_id"],
                    "filename": row["filename"],
                    "chunk_index": row["chunk_index"],
                    "page_number": row["page_number"],
                    "content": row["content"],
                    "distance": None,
                    "similarity": None,
                })

        return list(documents_by_id.values())
