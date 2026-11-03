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

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        document_id: str | None = None,
    ) -> list[dict]:

        if not query_embedding:
            raise ValueError("Query embedding cannot be empty.")

        if top_k < 1:
            raise ValueError("top_k must be greater than zero.")

        query_filter = (
            {"document_id": document_id}
            if document_id
            else None
        )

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
