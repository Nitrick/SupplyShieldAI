import pytest

from app.services.rag.indexing_service import IndexingService


DOCUMENT_ID = "doc-test-001"


class FakeDocumentRepository:

    def __init__(self, document_exists=True, chunks=None):
        self.document_exists = document_exists
        self.index_status = "PENDING"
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
            "index_status": self.index_status,
        }

    def list_chunks(self, document_id):
        return self.chunks

    def update_index_status(self, document_id, status):
        if not self.document_exists:
            raise ValueError("Document not found.")

        self.index_status = status


def test_index_document_marks_document_as_indexed():

    service, vector_repository = create_service()

    result = service.index_document(DOCUMENT_ID)

    assert result["index_status"] == "INDEXED"
    assert service.document_repository.index_status == "INDEXED"
    assert vector_repository.count() == 1


def test_index_document_marks_document_failed_on_embedding_error():

    service, vector_repository = create_service()

    class FailingEmbeddingService:

        model = "test-model"

        def embed_texts(self, texts):
            raise RuntimeError("Embedding service unavailable.")

    service.embedding_service = FailingEmbeddingService()

    with pytest.raises(
        RuntimeError,
        match="Embedding service unavailable",
    ):
        service.index_document(DOCUMENT_ID)

    assert service.document_repository.index_status == "FAILED"
    assert vector_repository.sync_calls == 0
    assert vector_repository.count() == 0


class FakeEmbeddingService:

    model = "test-embedding-model"

    def embed_texts(self, texts):
        return [
            [0.1, 0.2, 0.3]
            for _ in texts
        ]


class FakeVectorRepository:

    def __init__(self):
        self.vectors = {}
        self.sync_calls = 0

    def sync_document_chunks(
        self,
        document_id: str,
        chunks: list[dict],
        embeddings: list[list[float]],
    ) -> int:

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Chunk count and embedding count must match."
            )

        if any(
            chunk["document_id"] != document_id
            for chunk in chunks
        ):
            raise ValueError(
                "All chunks must belong to the specified document."
            )

        self.sync_calls += 1

        # Remove previously stored vectors for this document.
        self.vectors = {
            chunk_id: vector
            for chunk_id, vector in self.vectors.items()
            if vector["document_id"] != document_id
        }

        # Store the latest chunks and embeddings.
        for chunk, embedding in zip(chunks, embeddings):
            self.vectors[chunk["chunk_id"]] = {
                "document_id": document_id,
                "content": chunk["content"],
                "embedding": embedding,
            }

        return len(chunks)

    def count(self) -> int:
        return len(self.vectors)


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


def test_reindexing_removes_obsolete_chunks():

    service, vector_repository = create_service()

    # Start with two chunks for the same document.
    service.document_repository.chunks = [
        {
            "chunk_id": "chunk-old-001",
            "document_id": DOCUMENT_ID,
            "chunk_index": 0,
            "content": "Original supplier policy section one.",
            "page_number": None,
        },
        {
            "chunk_id": "chunk-old-002",
            "document_id": DOCUMENT_ID,
            "chunk_index": 1,
            "content": "Original supplier policy section two.",
            "page_number": None,
        },
    ]

    # First indexing should create two vectors.
    first_result = service.index_document(DOCUMENT_ID)

    assert first_result["indexed_chunks"] == 2
    assert vector_repository.count() == 2

    # Simulate re-chunking: only one new chunk remains.
    service.document_repository.chunks = [
        {
            "chunk_id": "chunk-new-001",
            "document_id": DOCUMENT_ID,
            "chunk_index": 0,
            "content": "Updated supplier policy.",
            "page_number": None,
        }
    ]

    # Re-index the updated document.
    second_result = service.index_document(DOCUMENT_ID)

    assert second_result["indexed_chunks"] == 1
    assert vector_repository.count() == 1

    assert "chunk-new-001" in vector_repository.vectors
    assert "chunk-old-001" not in vector_repository.vectors
    assert "chunk-old-002" not in vector_repository.vectors


def test_embedding_failure_does_not_sync_vectors():

    service, vector_repository = create_service()

    class FailingEmbeddingService:

        model = "test-model"

        def embed_texts(self, texts):
            raise RuntimeError("Embedding service unavailable.")

    service.embedding_service = FailingEmbeddingService()

    try:
        service.index_document(DOCUMENT_ID)
        assert False, "Expected embedding failure."
    except RuntimeError as exc:
        assert str(exc) == "Embedding service unavailable."

    assert vector_repository.sync_calls == 0
    assert vector_repository.count() == 0


def test_embedding_count_mismatch_does_not_sync_vectors():

    service, vector_repository = create_service()

    class InvalidEmbeddingService:

        model = "test-model"

        def embed_texts(self, texts):
            return []

    service.embedding_service = InvalidEmbeddingService()

    try:
        service.index_document(DOCUMENT_ID)
        assert False, "Expected embedding count mismatch."
    except RuntimeError as exc:
        assert "Embedding count does not match" in str(exc)

    assert vector_repository.sync_calls == 0
    assert vector_repository.count() == 0
