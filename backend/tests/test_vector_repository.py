
import chromadb
import pytest

from uuid import uuid4

from app.repositories.rag.vector_repository import VectorRepository


def create_repository():

    client = chromadb.EphemeralClient()

    repository = VectorRepository.__new__(VectorRepository)

    repository.client = client
    repository.collection = client.get_or_create_collection(
        name=f"supplyshield-test-{uuid4().hex}",
        metadata={"hnsw:space": "cosine"},
    )

    return repository


def create_chunk(
    chunk_id: str,
    document_id: str,
    content: str,
    chunk_index: int = 0,
):
    return {
        "chunk_id": chunk_id,
        "document_id": document_id,
        "chunk_index": chunk_index,
        "content": content,
        "page_number": None,
    }


def test_sync_document_chunks_inserts_vectors():

    repository = create_repository()

    chunks = [
        create_chunk(
            "chunk-001",
            "document-001",
            "Supplier policy section one.",
        ),
        create_chunk(
            "chunk-002",
            "document-001",
            "Supplier policy section two.",
            1,
        ),
    ]

    embeddings = [
        [0.1, 0.2, 0.3],
        [0.4, 0.5, 0.6],
    ]

    result = repository.sync_document_chunks(
        document_id="document-001",
        chunks=chunks,
        embeddings=embeddings,
    )

    assert result == 2
    assert repository.count() == 2

    stored = repository.get_by_ids(
        ["chunk-001", "chunk-002"]
    )

    assert len(stored["ids"]) == 2


def test_sync_document_chunks_removes_obsolete_vectors():

    repository = create_repository()

    document_id = "document-001"

    original_chunks = [
        create_chunk(
            "chunk-old-001",
            document_id,
            "Original section one.",
        ),
        create_chunk(
            "chunk-old-002",
            document_id,
            "Original section two.",
            1,
        ),
    ]

    original_embeddings = [
        [0.1, 0.2, 0.3],
        [0.4, 0.5, 0.6],
    ]

    repository.sync_document_chunks(
        document_id,
        original_chunks,
        original_embeddings,
    )

    assert repository.count() == 2

    updated_chunks = [
        create_chunk(
            "chunk-new-001",
            document_id,
            "Updated supplier policy.",
        )
    ]

    updated_embeddings = [
        [0.7, 0.8, 0.9]
    ]

    result = repository.sync_document_chunks(
        document_id,
        updated_chunks,
        updated_embeddings,
    )

    assert result == 1
    assert repository.count() == 1

    stored = repository.get_by_ids(
        [
            "chunk-old-001",
            "chunk-old-002",
            "chunk-new-001",
        ]
    )

    assert stored["ids"] == ["chunk-new-001"]


def test_sync_document_chunks_preserves_other_documents():

    repository = create_repository()

    repository.sync_document_chunks(
        "document-001",
        [
            create_chunk(
                "chunk-doc-001",
                "document-001",
                "First supplier policy.",
            )
        ],
        [[0.1, 0.2, 0.3]],
    )

    repository.sync_document_chunks(
        "document-002",
        [
            create_chunk(
                "chunk-doc-002",
                "document-002",
                "Second supplier policy.",
            )
        ],
        [[0.4, 0.5, 0.6]],
    )

    # Update only document-001.
    repository.sync_document_chunks(
        "document-001",
        [
            create_chunk(
                "chunk-doc-001-new",
                "document-001",
                "Updated first supplier policy.",
            )
        ],
        [[0.7, 0.8, 0.9]],
    )

    assert repository.count() == 2

    first_document = repository.collection.get(
        where={"document_id": "document-001"},
        include=["metadatas"],
    )

    second_document = repository.collection.get(
        where={"document_id": "document-002"},
        include=["metadatas"],
    )

    assert first_document["ids"] == ["chunk-doc-001-new"]
    assert second_document["ids"] == ["chunk-doc-002"]


def test_sync_document_chunks_rejects_embedding_count_mismatch():

    repository = create_repository()

    chunks = [
        create_chunk(
            "chunk-001",
            "document-001",
            "Supplier policy.",
        )
    ]

    with pytest.raises(
        ValueError,
        match="Chunk count and embedding count must match",
    ):
        repository.sync_document_chunks(
            "document-001",
            chunks,
            [],
        )

    assert repository.count() == 0


def test_sync_document_chunks_rejects_wrong_document_id():

    repository = create_repository()

    chunks = [
        create_chunk(
            "chunk-001",
            "document-002",
            "Supplier policy.",
        )
    ]

    with pytest.raises(
        ValueError,
        match="All chunks must belong to the specified document",
    ):
        repository.sync_document_chunks(
            "document-001",
            chunks,
            [[0.1, 0.2, 0.3]],
        )

    assert repository.count() == 0
