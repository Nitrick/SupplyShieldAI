from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.core.config import settings

from app.api.routes.risks import router as risks_router

from app.api.routes.dashboard import router as dashboard_router

from app.api.routes.recovery import router as recovery_router

from app.api.routes.documents import router as documents_router

from app.api.routes.gdelt import router as gdelt_router

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Autonomous Supply Chain Risk and Recovery Platform"
    ),
)


app.include_router(health_router, prefix="/api")
app.include_router(risks_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(recovery_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(gdelt_router, prefix="/api")

@app.get("/")
def root():
    return {
        "application": settings.app_name,
        "message": "SupplyShield AI backend is running",
        "documentation": "/docs",
    }