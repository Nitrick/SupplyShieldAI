"""System-under-test for supplier evidence extraction.

Cases supply document chunks as plain strings. A stub repository stands in for
SQLite so the real EvidenceService extraction logic runs unchanged.
"""
from __future__ import annotations

from evals.targets import traceable

from app.services.recovery.evidence_service import EvidenceService


class _StubDocumentRepository:
    def __init__(self, documents: list[dict]):
        self._documents = documents

    def list_indexed_documents_with_chunks(self) -> list[dict]:
        return self._documents


def chunk_id(doc_index: int, chunk_index: int) -> str:
    return f"d{doc_index}-c{chunk_index}"


def build_documents(raw_documents: list[dict]) -> list[dict]:
    documents = []
    for d, raw in enumerate(raw_documents):
        document_id = f"doc-{d}"
        documents.append(
            {
                "document_id": document_id,
                "filename": raw["filename"],
                "index_status": "INDEXED",
                "chunks": [
                    {
                        "document_id": document_id,
                        "chunk_id": chunk_id(d, c),
                        "filename": raw["filename"],
                        "chunk_index": c,
                        "page_number": None,
                        "content": content,
                        "distance": None,
                        "similarity": None,
                    }
                    for c, content in enumerate(raw["chunks"])
                ],
            }
        )
    return documents


@traceable(name="extract_supplier_evidence", run_type="chain")
def extract_evidence(inputs: dict) -> dict:
    repository = _StubDocumentRepository(build_documents(inputs["documents"]))
    service = EvidenceService(document_repository=repository)
    suppliers, coverage = service.extract_supplier_evidence_with_coverage()
    return {
        "suppliers": [s.model_dump(mode="json") for s in suppliers],
        "coverage": coverage.model_dump(mode="json"),
    }
