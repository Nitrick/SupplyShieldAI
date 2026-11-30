
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.rag import get_retrieval_service
from app.core.dependencies import (
    get_current_user,
    get_provider_config_service,
)
from app.schemas.research import (
    ResearchChatRequest,
    ResearchChatResponse,
)
from app.services.ai.provider_config_service import (
    ProviderConfigService,
)
from app.services.rag.retrieval_service import RetrievalService
from app.services.research.research_copilot_service import (
    ResearchCopilotService,
)

router = APIRouter(
    prefix="/research",
    tags=["Research Copilot"],
)


@router.post(
    "/chat",
    response_model=ResearchChatResponse,
)
async def research_chat(
    request: ResearchChatRequest,
    current_user: dict = Depends(get_current_user),
    retrieval_service: RetrievalService = Depends(
        get_retrieval_service
    ),
    provider_config_service: ProviderConfigService = Depends(
        get_provider_config_service
    ),
):
    try:
        runtime_config = (
            provider_config_service.get_runtime_config(
                current_user["user_id"]
            )
        )

        service = ResearchCopilotService(retrieval_service)

        return await service.chat(
            message=request.message,
            history=request.history,
            use_uploaded_data=request.use_uploaded_data,
            use_public_research=request.use_public_research,
            provider=runtime_config["provider"],
            api_key=runtime_config.get("api_key"),
            requested_model=runtime_config["model"],
            protocol=runtime_config.get("protocol"),
            endpoint_url=runtime_config.get("endpoint_url"),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
