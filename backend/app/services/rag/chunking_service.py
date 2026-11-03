from pathlib import Path

from app.repositories.rag.document_repository import DocumentRepository
from app.services.rag.text_chunker import TextChunker


class ChunkingService:

    def __init__(
        self,
        repository: DocumentRepository,
        chunker: TextChunker | None = None,
    ):
        self.repository = repository
        self.chunker = chunker or TextChunker()

    def chunk_document(self, document_id: str):
        document = self.repository.get_by_id(document_id)

        if document is None:
            raise ValueError("Document not found.")

        extracted_path = Path(document["extracted_path"])

        if not extracted_path.exists():
            raise FileNotFoundError(
                "Extracted document text was not found."
            )

        text = extracted_path.read_text(
            encoding="utf-8"
        )

        chunks = self.chunker.chunk_document(text)

        if not chunks:
            raise ValueError(
                "No chunks could be generated from the document."
            )

        self.repository.replace_chunks(
            document_id,
            chunks,
        )

        stored_chunks = self.repository.list_chunks(
            document_id
        )

        return {
            "documentId": document_id,
            "filename": document["filename"],
            "chunkCount": len(stored_chunks),
            "chunkingConfiguration": {
                "chunkSize": self.chunker.chunk_size,
                "overlap": self.chunker.overlap,
                "minimumChunkSize": self.chunker.min_chunk_size,
            },
            "chunks": stored_chunks,
        }

    def get_chunks(self, document_id: str):
        document = self.repository.get_by_id(document_id)

        if document is None:
            raise ValueError("Document not found.")

        chunks = self.repository.list_chunks(document_id)

        return {
            "documentId": document_id,
            "filename": document["filename"],
            "chunkCount": len(chunks),
            "chunks": chunks,
        }