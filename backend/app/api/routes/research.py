
from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies.rag import get_retrieval_service
from app.core.dependencies import (
    get_current_user_when_enforced,
    get_provider_config_service,
)
from app.schemas.research import ResearchChatRequest, ResearchChatResponse
from app.services.ai.provider_config_service import ProviderConfigService
from app.services.rag.retrieval_service import RetrievalService
from app.services.research.research_copilot_service import ResearchCopilotService

router = APIRouter(prefix="/research", tags=["Research Copilot"])


@router.post("/chat", response_model=ResearchChatResponse)
async def research_chat(
    request: ResearchChatRequest,
    retrieval_service: RetrievalService = Depends(get_retrieval_service),
    current_user: dict | None = Depends(get_current_user_when_enforced),
    provider_config_service: ProviderConfigService = Depends(
        get_provider_config_service
    ),
):
    service = ResearchCopilotService(retrieval_service)

    try:
        provider = request.provider
        api_key = (
            request.api_key.get_secret_value()
            if request.api_key
            else None
        )
        requested_model = request.model

        # The UI may provide a one-shot personal key. When it does not, use
        # the authenticated user's encrypted configuration. A workspace
        # request intentionally means "use the saved workspace/default
        # configuration" rather than forcing the process-level default.
        if current_user is not None and not api_key:
            runtime_config = provider_config_service.get_runtime_config(
                current_user["user_id"]
            )

            if provider == "workspace":
                provider = runtime_config["provider"]
                api_key = runtime_config["api_key"]
                requested_model = requested_model or runtime_config["model"]
            elif provider == runtime_config["provider"]:
                api_key = runtime_config["api_key"]
                requested_model = requested_model or runtime_config["model"]

        return await service.chat(
            message=request.message,
            history=request.history,
            use_uploaded_data=request.use_uploaded_data,
            use_public_research=request.use_public_research,
            provider=provider,
            api_key=api_key,
            requested_model=requested_model,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
