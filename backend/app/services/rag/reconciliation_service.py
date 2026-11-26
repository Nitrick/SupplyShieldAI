from app.repositories.rag.document_repository import DocumentRepository
from app.repositories.rag.vector_repository import VectorRepository


class IndexReconciliationService:
    """Compare authoritative SQLite chunks with stored vector IDs."""

    def __init__(
        self,
        document_repository: DocumentRepository,
        vector_repository: VectorRepository,
    ):
        self.document_repository = document_repository
        self.vector_repository = vector_repository

    def reconcile(self, document_id: str) -> dict:
        document = self.document_repository.get_by_id(document_id)

        if document is None:
            raise ValueError("Document not found.")

        sqlite_chunk_ids = set(
            self.document_repository.list_chunk_ids(document_id)
        )
        vector_chunk_ids = set(
            self.vector_repository.list_document_chunk_ids(document_id)
        )

        missing_vector_ids = sorted(
            sqlite_chunk_ids - vector_chunk_ids
        )
        orphan_vector_ids = sorted(
            vector_chunk_ids - sqlite_chunk_ids
        )
        consistent = not missing_vector_ids and not orphan_vector_ids

        return {
            "document_id": document_id,
            "filename": document["filename"],
            "index_status": document["index_status"],
            "status": "CONSISTENT" if consistent else "DRIFT_DETECTED",
            "sqlite_chunk_count": len(sqlite_chunk_ids),
            "vector_chunk_count": len(vector_chunk_ids),
            "missing_vector_ids": missing_vector_ids,
            "orphan_vector_ids": orphan_vector_ids,
        }
