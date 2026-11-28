
from datetime import datetime, timezone

from app.repositories.rag.document_repository import DocumentRepository


def create_document(
    repository: DocumentRepository,
    document_id: str,
    filename: str,
):
    repository.create({
        "document_id": document_id,
        "filename": filename,
        "file_type": "txt",
        "content_type": "text/plain",
        "file_size": 100,
        "sha256": f"hash-{document_id}",
        "original_path": f"uploads/{filename}",
        "extracted_path": f"extracted/{filename}",
        "page_count": 1,
        "extraction_status": "COMPLETED",
        "index_status": "PENDING",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })


def create_chunks(repository, document_id, contents):
    repository.replace_chunks(
        document_id,
        [
            {
                "chunk_index": index,
                "content": content,
                "page_number": index + 1,
                "character_count": len(content),
            }
            for index, content in enumerate(contents)
        ],
    )


def test_returns_all_indexed_documents_and_chunks_in_order(tmp_path):
    repository = DocumentRepository(tmp_path / "documents.db")

    create_document(repository, "doc-001", "supplier-a.txt")
    create_chunks(
        repository,
        "doc-001",
        ["First chunk", "Second chunk", "Third chunk"],
    )
    repository.update_index_status("doc-001", "INDEXED")

    create_document(repository, "doc-002", "supplier-b.txt")
    create_chunks(repository, "doc-002", ["Another supplier policy"])
    repository.update_index_status("doc-002", "INDEXED")

    documents = repository.list_indexed_documents_with_chunks()

    assert len(documents) == 2

    first_document = next(
        document for document in documents
        if document["document_id"] == "doc-001"
    )

    assert first_document["index_status"] == "INDEXED"
    assert [
        chunk["content"] for chunk in first_document["chunks"]
    ] == [
        "First chunk",
        "Second chunk",
        "Third chunk",
    ]

    assert [
        chunk["chunk_index"] for chunk in first_document["chunks"]
    ] == [0, 1, 2]

    assert all(
        chunk["distance"] is None
        and chunk["similarity"] is None
        for document in documents
        for chunk in document["chunks"]
    )


def test_includes_indexed_document_without_chunks(tmp_path):
    repository = DocumentRepository(tmp_path / "documents.db")

    create_document(repository, "doc-empty", "empty.txt")
    repository.update_index_status("doc-empty", "INDEXED")

    documents = repository.list_indexed_documents_with_chunks()

    assert len(documents) == 1
    assert documents[0]["document_id"] == "doc-empty"
    assert documents[0]["chunks"] == []


def test_excludes_non_indexed_documents(tmp_path):
    repository = DocumentRepository(tmp_path / "documents.db")

    statuses = ["PENDING", "INDEXING", "FAILED", "INDEXED"]

    for index, status in enumerate(statuses):
        document_id = f"doc-{index}"
        create_document(repository, document_id, f"{document_id}.txt")
        repository.update_index_status(document_id, status)

    documents = repository.list_indexed_documents_with_chunks()

    assert len(documents) == 1
    assert documents[0]["document_id"] == "doc-3"
    assert documents[0]["index_status"] == "INDEXED"
