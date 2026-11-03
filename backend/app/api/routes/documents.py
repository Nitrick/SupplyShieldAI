from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.config import PROJECT_ROOT
from app.repositories.rag.document_repository import DocumentRepository
from app.services.rag.document_service import DocumentService

from app.services.rag.chunking_service import ChunkingService

from app.services.rag.indexing_service import IndexingService

from app.schemas.retrieval import DocumentSearchRequest
from app.services.rag.retrieval_service import RetrievalService


router = APIRouter(
    prefix="/documents",
    tags=["Document Intelligence"],
)

RAG_STORAGE = PROJECT_ROOT / "data" / "rag"

repository = DocumentRepository(
    RAG_STORAGE / "database" / "documents.db"
)

document_service = DocumentService(
    RAG_STORAGE,
    repository,
)

chunking_service = ChunkingService(repository)
indexing_service = IndexingService(
    document_repository=repository,
)

retrieval_service = RetrievalService(
    document_repository=repository,
)


def public_document(document: dict):
    return {
        key: value
        for key, value in document.items()
        if key not in {"original_path", "extracted_path"}
    }


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    try:
        content = await file.read(
            DocumentService.MAX_FILE_SIZE + 1
        )

        result = document_service.ingest(
            filename=file.filename or "",
            content=content,
            content_type=file.content_type,
        )

        return {
            "message": (
                "Document already exists."
                if result["duplicate"]
                else "Document uploaded and text extracted successfully."
            ),
            "duplicate": result["duplicate"],
            "document": public_document(result["document"]),
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    finally:
        await file.close()


@router.get("")
def list_documents():
    documents = document_service.list_documents()

    return {
        "documentCount": len(documents),
        "documents": [
            public_document(document)
            for document in documents
        ],
    }


@router.get("/{document_id}")
def get_document(document_id: str):
    document = document_service.get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return public_document(document)


@router.post("/{document_id}/chunk")
def chunk_document(document_id: str):
    try:
        return chunking_service.chunk_document(document_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404 if str(exc) == "Document not found." else 400,
            detail=str(exc),
        ) from exc

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc


@router.get("/{document_id}/chunks")
def get_document_chunks(document_id: str):
    try:
        return chunking_service.get_chunks(document_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.post("/{document_id}/index")
def index_document(document_id: str):

    try:
        return indexing_service.index_document(document_id)

    except ValueError as exc:
        status_code = (
            404
            if str(exc) == "Document not found."
            else 400
        )

        raise HTTPException(
            status_code=status_code,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc


@router.get("/index/status")
def get_index_status():
    return indexing_service.get_index_status()


@router.post("/search")
def search_documents(request: DocumentSearchRequest):

    try:
        return retrieval_service.search(
            query=request.query,
            top_k=request.top_k,
            document_id=request.document_id,
        )

    except ValueError as exc:
        status_code = (
            404 if str(exc) == "Document not found." else 400
        )

        raise HTTPException(
            status_code=status_code,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc
