import pytest

from app.services.rag.indexing_service import IndexingService


DOCUMENT_ID = "doc-test-001"


class FakeDocumentRepository:

    def __init__(self, document_exists=True, chunks=None):
        self.document_exists = document_exists
        self.chunks = (
            chunks
            if chunks is not None
            else [
                {
                    "chunk_id": "chunk-001",
                    "document_id": DOCUMENT_ID,
                    "chunk_index": 0,
                    "content": "Supplier standard lead time is 10 days.",
                    "page_number": None,
                    "character_count": 40,
                }
            ]
        )

    def get_by_id(self, document_id):
        if not self.document_exists:
            return None

        return {
            "document_id": document_id,
            "filename": "supplier-policy.txt",
        }

    def list_chunks(self, document_id):
        return self.chunks


class FakeEmbeddingService:

    model = "test-embedding-model"

    def embed_texts(self, texts):
        return [
            [0.1, 0.2, 0.3]
            for _ in texts
        ]


class FakeVectorRepository:

    def __init__(self):
        self.records = {}

    def upsert_chunks(self, chunks, embeddings):

        for chunk, embedding in zip(chunks, embeddings):
            self.records[chunk["chunk_id"]] = {
                "chunk": chunk,
                "embedding": embedding,
            }

        return len(chunks)

    def count(self):
        return len(self.records)


def create_service(
    document_exists=True,
    chunks=None,
):
    repository = FakeDocumentRepository(
        document_exists=document_exists,
        chunks=chunks,
    )

    embedding_service = FakeEmbeddingService()
    vector_repository = FakeVectorRepository()

    service = IndexingService(
        document_repository=repository,
        embedding_service=embedding_service,
        vector_repository=vector_repository,
    )

    return service, vector_repository


def test_index_document_successfully():

    service, vector_repository = create_service()

    result = service.index_document(DOCUMENT_ID)

    assert result["document_id"] == DOCUMENT_ID
    assert result["filename"] == "supplier-policy.txt"
    assert result["indexed_chunks"] == 1
    assert result["embedding_dimension"] == 3

    assert vector_repository.count() == 1


def test_index_document_rejects_unknown_document():

    service, _ = create_service(
        document_exists=False,
    )

    with pytest.raises(ValueError, match="Document not found"):
        service.index_document(DOCUMENT_ID)


def test_index_document_rejects_document_without_chunks():

    service, _ = create_service(chunks=[])

    with pytest.raises(ValueError, match="no chunks"):
        service.index_document(DOCUMENT_ID)


def test_reindexing_does_not_duplicate_vectors():

    service, vector_repository = create_service()

    service.index_document(DOCUMENT_ID)
    service.index_document(DOCUMENT_ID)

    assert vector_repository.count() == 1
