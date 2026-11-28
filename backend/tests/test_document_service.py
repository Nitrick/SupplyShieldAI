from app.repositories.rag.document_repository import DocumentRepository
from app.services.rag.document_service import DocumentService
from app.services.rag.chunking_service import ChunkingService
from app.services.rag.text_chunker import TextChunker


def test_document_chunks_are_persisted_and_replaced(tmp_path):
    repository = DocumentRepository(
        tmp_path / "database" / "documents.db"
    )

    document_service = DocumentService(
        tmp_path,
        repository,
    )

    result = document_service.ingest(
        "supplier-policy.txt",
        (
            b"Supplier lead time is 10 days.\n\n"
            b"Expedited lead time is 5 days.\n\n"
            b"Minimum order quantity is 100 kg."
        ),
    )

    document_id = result["document"]["document_id"]

    chunking_service = ChunkingService(
        repository,
        TextChunker(chunk_size=1000),
    )

    first_result = chunking_service.chunk_document(document_id)

    assert repository.get_by_id(document_id)["index_status"] == "PENDING"

    assert first_result["chunkCount"] == 1

    first_chunk_id = first_result["chunks"][0]["chunk_id"]

    second_result = chunking_service.chunk_document(document_id)

    assert repository.get_by_id(document_id)["index_status"] == "PENDING"

    assert second_result["chunkCount"] == 1

    second_chunk_id = second_result["chunks"][0]["chunk_id"]

    assert first_chunk_id == second_chunk_id
    assert repository.count_chunks(document_id) == 1



def test_missing_document_is_rejected(tmp_path):
    repository = DocumentRepository(
        tmp_path / "database" / "documents.db"
    )

    chunking_service = ChunkingService(repository)

    try:
        chunking_service.chunk_document("unknown-document")

        assert False, "Expected missing document error."

    except ValueError as exc:
        assert "Document not found" in str(exc)