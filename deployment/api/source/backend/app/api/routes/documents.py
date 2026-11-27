
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.dependencies.rag import (
    get_chunking_service,
    get_document_service,
    get_indexing_service,
    get_reconciliation_service,
    get_retrieval_service,
)

from app.schemas.retrieval import DocumentSearchRequest

from app.services.rag.chunking_service import ChunkingService
from app.services.rag.document_service import DocumentService
from app.services.rag.indexing_service import IndexingService
from app.services.rag.retrieval_service import RetrievalService
from app.services.rag.reconciliation_service import (
    IndexReconciliationService,
)


router = APIRouter(
    prefix="/documents",
    tags=["Document Intelligence"],
)


def public_document(document: dict):
    return {
        key: value
        for key, value in document.items()
        if key not in {"original_path", "extracted_path"}
    }


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    document_service: DocumentService = Depends(get_document_service),
):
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
def list_documents(
    document_service: DocumentService = Depends(get_document_service),
):
    documents = document_service.list_documents()

    return {
        "documentCount": len(documents),
        "documents": [
            public_document(document)
            for document in documents
        ],
    }


@router.get("/{document_id}")
def get_document(
    document_id: str,
    document_service: DocumentService = Depends(get_document_service),
):
    document = document_service.get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return public_document(document)


@router.post("/{document_id}/chunk")
def chunk_document(
    document_id: str,
    chunking_service: ChunkingService = Depends(get_chunking_service),
):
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
def get_document_chunks(
    document_id: str,
    chunking_service: ChunkingService = Depends(get_chunking_service),
):
    try:
        return chunking_service.get_chunks(document_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.get("/{document_id}/index/reconciliation")
def reconcile_document_index(
    document_id: str,
    reconciliation_service: IndexReconciliationService = Depends(
        get_reconciliation_service
    ),
):
    try:
        return reconciliation_service.reconcile(document_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.post("/{document_id}/index")
def index_document(
    document_id: str,
    indexing_service: IndexingService = Depends(get_indexing_service),
):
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
def get_index_status(
    indexing_service: IndexingService = Depends(get_indexing_service),
):
    return indexing_service.get_index_status()


@router.post("/search")
def search_documents(
    request: DocumentSearchRequest,
    retrieval_service: RetrievalService = Depends(get_retrieval_service),
):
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
