from fastapi import Depends, FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.auth import router as auth_router
from app.core.config import settings
from app.core.dependencies import get_current_user_when_enforced
from app.core.observability import (
    RequestContextMiddleware,
    configure_logging,
)

from app.api.routes.risks import router as risks_router

from app.api.routes.dashboard import router as dashboard_router

from app.api.routes.recovery import router as recovery_router

from app.api.routes.documents import router as documents_router

from app.api.routes.gdelt import router as gdelt_router
from app.api.routes.incident_risks import router as incident_risks_router
from app.api.routes.agentic import router as agentic_router
from app.api.routes.operations import router as operations_router
from app.api.routes.research import router as research_router

from app.api.routes.provider_config import router as provider_config_router

from fastapi.middleware.cors import CORSMiddleware

configure_logging()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Autonomous Supply Chain Risk and Recovery Platform"
    ),
)

app.add_middleware(RequestContextMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(
    provider_config_router,
    prefix="/api",
)
business_api_dependencies = [Depends(get_current_user_when_enforced)]

app.include_router(
    risks_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    dashboard_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    recovery_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    documents_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    gdelt_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    incident_risks_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    agentic_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    operations_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)
app.include_router(
    research_router,
    prefix="/api",
    dependencies=business_api_dependencies,
)

@app.get("/")
def root():
    return {
        "application": settings.app_name,
        "message": "SupplyShield AI backend is running",
        "documentation": "/docs",
    }
