import chromadb

from pathlib import Path

from app.core.config import settings


class VectorRepository:

    def __init__(self):

        persist_directory = Path(
            settings.chroma_persist_directory
        )

        persist_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.client = chromadb.PersistentClient(
            path=str(persist_directory)
        )

        self.collection = self.client.get_or_create_collection(
            name=settings.chroma_collection_name,
            metadata={
                "description": "SupplyShield AI document embeddings",
                "embedding_model": settings.embedding_model,
                "hnsw:space": "cosine",
            },
        )

    def upsert_chunks(
        self,
        chunks: list[dict],
        embeddings: list[list[float]],
    ):

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Chunk count and embedding count must match."
            )

        if not chunks:
            return 0

        self.collection.upsert(
            ids=[
                chunk["chunk_id"]
                for chunk in chunks
            ],
            embeddings=embeddings,
            documents=[
                chunk["content"]
                for chunk in chunks
            ],
            metadatas=[
                {
                    "document_id": chunk["document_id"],
                    "chunk_index": chunk["chunk_index"],
                    "page_number": (
                        chunk["page_number"]
                        if chunk["page_number"] is not None
                        else -1
                    ),
                }
                for chunk in chunks
            ],
        )

        return len(chunks)

    def count(self) -> int:
        return self.collection.count()

    def get_by_ids(self, ids: list[str]) -> dict:

        return self.collection.get(
            ids=ids,
            include=["documents", "metadatas"],
        )

    def list_document_chunk_ids(self, document_id: str) -> list[str]:
        result = self.collection.get(
            where={"document_id": document_id},
            include=["metadatas"],
        )

        return list(result.get("ids", []))

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        document_id: str | None = None,
        allowed_document_ids: list[str] | None = None,
    ) -> list[dict]:

        if not query_embedding:
            raise ValueError("Query embedding cannot be empty.")

        if top_k < 1:
            raise ValueError("top_k must be greater than zero.")

        if document_id:
            query_filter = {"document_id": document_id}

        elif allowed_document_ids is not None:
            if not allowed_document_ids:
                return []

            query_filter = {
                "document_id": {
                    "$in": allowed_document_ids
                }
            }

        else:
            query_filter = None

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=query_filter,
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

        ids = results["ids"][0]
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        matches = []

        for index, chunk_id in enumerate(ids):

            distance = distances[index]

            matches.append({
                "chunk_id": chunk_id,
                "content": documents[index],
                "metadata": metadatas[index],
                "distance": distance,
                "similarity": max(0.0, min(1.0, 1.0 - distance)),
            })

        return matches

    def sync_document_chunks(
        self,
        document_id: str,
        chunks: list[dict],
        embeddings: list[list[float]],
    ) -> int:
        """
        Synchronize all vectors belonging to one document.

        New/current chunks are upserted first.
        Vectors belonging to old chunks are then deleted.

        This operation is retry-safe, but ChromaDB upsert and delete
        are not one atomic transaction.
        """

        if not document_id:
            raise ValueError("Document ID cannot be empty.")

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Chunk count and embedding count must match."
            )

        if any(
            chunk.get("document_id") != document_id
            for chunk in chunks
        ):
            raise ValueError(
                "All chunks must belong to the specified document."
            )

        # Identify the vectors currently stored for this document.
        existing = self.collection.get(
            where={"document_id": document_id},
            include=["metadatas"],
        )

        existing_ids = set(existing["ids"])

        # Identify the chunk IDs that should remain after synchronization.
        current_ids = {
            chunk["chunk_id"]
            for chunk in chunks
        }

        # Store the current chunks before removing old vectors.
        if chunks:
            self.upsert_chunks(chunks, embeddings)

        # Remove vectors that no longer exist in the SQLite chunk records.
        stale_ids = list(existing_ids - current_ids)

        if stale_ids:
            self.collection.delete(ids=stale_ids)

        return len(chunks)
