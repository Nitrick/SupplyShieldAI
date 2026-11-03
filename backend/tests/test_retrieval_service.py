import pytest

from app.services.rag.retrieval_service import RetrievalService


DOCUMENT_ID = "d6adaead-aa2c-421a-b836-0be088a1a09f"


class FakeDocumentRepository:

    def get_by_id(self, document_id):
        if document_id == DOCUMENT_ID:
            return {
                "document_id": DOCUMENT_ID,
                "filename": "supplier-policy.txt",
            }

        return None


class FakeEmbeddingService:

    model = "nomic-embed-text"

    def embed_query(self, query):
        return [0.1] * 768


class FakeVectorRepository:

    def search(self, query_embedding, top_k=5, document_id=None):
        return [
            {
                "chunk_id": "test-chunk-001",
                "content": "Expedited Lead Time: 5 days",
                "metadata": {
                    "document_id": DOCUMENT_ID,
                    "chunk_index": 0,
                    "page_number": -1,
                },
                "distance": 0.2,
                "similarity": 0.8,
            }
        ]


@pytest.fixture
def retrieval_service():
    return RetrievalService(
        document_repository=FakeDocumentRepository(),
        embedding_service=FakeEmbeddingService(),
        vector_repository=FakeVectorRepository(),
    )


def test_search_returns_relevant_evidence(retrieval_service):
    result = retrieval_service.search(
        query="What is the expedited lead time?"
    )

    assert result["result_count"] == 1
    assert result["results"][0]["content"] == (
        "Expedited Lead Time: 5 days"
    )
    assert result["results"][0]["filename"] == "supplier-policy.txt"


def test_search_preserves_source_metadata(retrieval_service):
    result = retrieval_service.search(
        query="What is the expedited lead time?"
    )

    evidence = result["results"][0]

    assert evidence["document_id"] == DOCUMENT_ID
    assert evidence["chunk_index"] == 0
    assert evidence["page_number"] is None
    assert evidence["chunk_id"] == "test-chunk-001"


def test_search_rejects_empty_query(retrieval_service):
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        retrieval_service.search("   ")


@pytest.mark.parametrize("top_k", [0, -1, 21])
def test_search_rejects_invalid_top_k(retrieval_service, top_k):
    with pytest.raises(ValueError, match="top_k must be between 1 and 20"):
        retrieval_service.search(
            query="Find supplier information",
            top_k=top_k,
        )


def test_search_rejects_missing_document(retrieval_service):
    with pytest.raises(ValueError, match="Document not found"):
        retrieval_service.search(
            query="Find supplier information",
            document_id="missing-document-id",
        )