from pathlib import Path

from app.core.config import PROJECT_ROOT
from app.repositories.rag.document_repository import DocumentRepository
from app.repositories.rag.vector_repository import VectorRepository
from app.services.rag.embedding_service import EmbeddingService


class IndexingService:

    def __init__(
        self,
        document_repository: DocumentRepository | None = None,
        embedding_service: EmbeddingService | None = None,
        vector_repository: VectorRepository | None = None,
    ):

        database_path = (
            PROJECT_ROOT
            / "data"
            / "rag"
            / "database"
            / "documents.db"
        )

        self.document_repository = (
            document_repository
            or DocumentRepository(database_path)
        )

        self.embedding_service = (
            embedding_service
            or EmbeddingService()
        )

        self.vector_repository = (
            vector_repository
            or VectorRepository()
        )

    def index_document(self, document_id: str):

        document = self.document_repository.get_by_id(
            document_id
        )

        if document is None:
            raise ValueError("Document not found.")

        chunks = self.document_repository.list_chunks(
            document_id
        )

        if not chunks:
            raise ValueError(
                "Document has no chunks. Chunk it before indexing."
            )

        # Block retrieval while the latest version is being indexed.
        self.document_repository.update_index_status(
            document_id,
            "INDEXING",
        )

        try:
            prepared_chunks = [
                {
                    **chunk,
                    "document_id": document_id,
                }
                for chunk in chunks
            ]

            texts = [
                chunk["content"]
                for chunk in prepared_chunks
            ]

            embeddings = self.embedding_service.embed_texts(texts)

            if len(embeddings) != len(prepared_chunks):
                raise RuntimeError(
                    "Embedding count does not match document chunk count."
                )

            indexed_count = self.vector_repository.sync_document_chunks(
                document_id=document_id,
                chunks=prepared_chunks,
                embeddings=embeddings,
            )

            # Mark indexed only after ChromaDB synchronization succeeds.
            self.document_repository.update_index_status(
                document_id,
                "INDEXED",
            )

            return {
                "document_id": document_id,
                "filename": document["filename"],
                "indexed_chunks": indexed_count,
                "embedding_model": self.embedding_service.model,
                "embedding_dimension": len(embeddings[0]),
                "vector_database": "ChromaDB",
                "index_status": "INDEXED",
            }

        except Exception:
            self.document_repository.update_index_status(
                document_id,
                "FAILED",
            )
            raise

    def get_index_status(self):
        return {
            "vector_database": "ChromaDB",
            "vector_count": self.vector_repository.count(),
            "embedding_model": self.embedding_service.model,
        }
