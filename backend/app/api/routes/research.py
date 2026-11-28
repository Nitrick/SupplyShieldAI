
from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies.rag import get_retrieval_service
from app.schemas.research import ResearchChatRequest, ResearchChatResponse
from app.services.rag.retrieval_service import RetrievalService
from app.services.research.research_copilot_service import ResearchCopilotService

router = APIRouter(prefix="/research", tags=["Research Copilot"])


@router.post("/chat", response_model=ResearchChatResponse)
async def research_chat(
    request: ResearchChatRequest,
    retrieval_service: RetrievalService = Depends(get_retrieval_service),
):
    service = ResearchCopilotService(retrieval_service)

    try:
        return await service.chat(
            message=request.message,
            history=request.history,
            use_uploaded_data=request.use_uploaded_data,
            use_public_research=request.use_public_research,
            provider=request.provider,
            api_key=(
                request.api_key.get_secret_value()
                if request.api_key
                else None
            ),
            requested_model=request.model,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
