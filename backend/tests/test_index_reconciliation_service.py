import pytest

from app.services.rag.reconciliation_service import (
    IndexReconciliationService,
)


class FakeDocumentRepository:
    def __init__(self, chunk_ids=None):
        self.chunk_ids = chunk_ids or []

    def get_by_id(self, document_id):
        if document_id != "doc-001":
            return None

        return {
            "document_id": document_id,
            "filename": "Test supplier document.txt",
            "index_status": "INDEXED",
        }

    def list_chunk_ids(self, document_id):
        return self.chunk_ids


class FakeVectorRepository:
    def __init__(self, chunk_ids=None):
        self.chunk_ids = chunk_ids or []

    def list_document_chunk_ids(self, document_id):
        return self.chunk_ids


def make_service(sqlite_ids, vector_ids):
    return IndexReconciliationService(
        document_repository=FakeDocumentRepository(sqlite_ids),
        vector_repository=FakeVectorRepository(vector_ids),
    )


def test_reconciliation_reports_consistent_document():
    result = make_service(
        ["chunk-001", "chunk-002"],
        ["chunk-002", "chunk-001"],
    ).reconcile("doc-001")

    assert result["status"] == "CONSISTENT"
    assert result["filename"] == "Test supplier document.txt"
    assert result["sqlite_chunk_count"] == 2
    assert result["vector_chunk_count"] == 2
    assert result["missing_vector_ids"] == []
    assert result["orphan_vector_ids"] == []


def test_reconciliation_reports_missing_and_orphan_vectors():
    result = make_service(
        ["chunk-current", "chunk-missing"],
        ["chunk-current", "chunk-orphan"],
    ).reconcile("doc-001")

    assert result["status"] == "DRIFT_DETECTED"
    assert result["missing_vector_ids"] == ["chunk-missing"]
    assert result["orphan_vector_ids"] == ["chunk-orphan"]


def test_reconciliation_rejects_unknown_document():
    with pytest.raises(ValueError, match="Document not found"):
        make_service([], []).reconcile("missing-document")
