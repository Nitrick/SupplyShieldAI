from app.repositories.rag.document_repository import DocumentRepository
from app.repositories.rag.vector_repository import VectorRepository
from app.services.rag.embedding_service import EmbeddingService


class RetrievalService:

    def __init__(
        self,
        document_repository: DocumentRepository | None = None,
        embedding_service: EmbeddingService | None = None,
        vector_repository: VectorRepository | None = None,
    ):
        self.document_repository = (
            document_repository or DocumentRepository()
        )
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_repository = vector_repository or VectorRepository()

    def search(
        self,
        query: str,
        top_k: int = 5,
        document_id: str | None = None,
    ) -> dict:

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if not 1 <= top_k <= 20:
            raise ValueError("top_k must be between 1 and 20.")

        if document_id:
            document = self.document_repository.get_by_id(
                document_id
            )

            if document is None:
                raise ValueError("Document not found.")

            if document["index_status"] != "INDEXED":
                raise ValueError(
                    "Document is not indexed. Index it before searching."
                )

            allowed_document_ids = None

        else:
            allowed_document_ids = (
                self.document_repository.list_indexed_document_ids()
            )

            if not allowed_document_ids:
                return {
                    "query": query.strip(),
                    "result_count": 0,
                    "results": [],
                }

        query_embedding = self.embedding_service.embed_query(
            query.strip()
        )

        matches = self.vector_repository.search(
            query_embedding=query_embedding,
            top_k=top_k,
            document_id=document_id,
            allowed_document_ids=allowed_document_ids,
        )

        results = []

        for match in matches:
            metadata = match["metadata"]
            source_document_id = metadata["document_id"]

            document = self.document_repository.get_by_id(
                source_document_id
            )

            # Defensive check in case vector metadata is inconsistent.
            if (
                document is None
                or document["index_status"] != "INDEXED"
            ):
                continue

            results.append({
                "chunk_id": match["chunk_id"],
                "document_id": source_document_id,
                "filename": document["filename"],
                "chunk_index": metadata["chunk_index"],
                "page_number": (
                    metadata["page_number"]
                    if metadata["page_number"] != -1
                    else None
                ),
                "content": match["content"],
                "distance": match["distance"],
                "similarity": match["similarity"],
            })

        return {
            "query": query.strip(),
            "result_count": len(results),
            "results": results,
        }
