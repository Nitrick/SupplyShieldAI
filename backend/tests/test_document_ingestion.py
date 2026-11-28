from app.repositories.rag.document_repository import DocumentRepository
from app.services.rag.document_service import DocumentService


def create_service(tmp_path):
    repository = DocumentRepository(
        tmp_path / "database" / "documents.db"
    )

    return DocumentService(
        tmp_path,
        repository,
    )


def test_ingest_text_document(tmp_path):
    service = create_service(tmp_path)

    content = (
        b"Supplier: Global Raw Materials Ltd\n"
        b"Lead time: 10 days\n"
        b"Material: Industrial Steel"
    )

    result = service.ingest(
        "supplier-policy.txt",
        content,
        "text/plain",
    )

    assert result["duplicate"] is False

    document = result["document"]

    assert document["filename"] == "supplier-policy.txt"
    assert document["file_type"] == "txt"
    assert document["extraction_status"] == "COMPLETED"

    extracted = (
        tmp_path / "extracted" /
        f"{document['document_id']}.txt"
    )

    assert extracted.exists()
    assert "Lead time: 10 days" in extracted.read_text(
        encoding="utf-8"
    )


def test_duplicate_document_is_not_stored_twice(tmp_path):
    service = create_service(tmp_path)

    content = b"Supplier lead time is 10 days."

    first = service.ingest("policy.txt", content)
    second = service.ingest("policy.txt", content)

    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert first["document"]["document_id"] == (
        second["document"]["document_id"]
    )

    assert len(service.list_documents()) == 1


def test_unsupported_document_format_is_rejected(tmp_path):
    service = create_service(tmp_path)

    try:
        service.ingest(
            "malicious.exe",
            b"some content",
        )
        assert False, "Expected unsupported format error."

    except ValueError as exc:
        assert "Unsupported file format" in str(exc)


def test_empty_document_is_rejected(tmp_path):
    service = create_service(tmp_path)

    try:
        service.ingest("empty.txt", b"")
        assert False, "Expected empty document error."

    except ValueError as exc:
        assert "empty" in str(exc).lower()