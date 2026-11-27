from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import PROJECT_ROOT, settings
from app.core.observability import get_request_id
from app.core.readiness import check_readiness

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.app_name,
        "version": settings.app_version,
        "request_id": get_request_id(),
    }


@router.get("/health/ready")
def readiness_check():
    report = check_readiness(
        PROJECT_ROOT / "data" / "rag" / "database" / "documents.db",
        settings.chroma_persist_directory,
    )

    if report["status"] != "ready":
        return JSONResponse(status_code=503, content=report)

    return report
