from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies.rag import get_agentic_workflow_service
from app.core.dependencies import require_roles_when_enforced
from app.schemas.agentic import (
    AgentApprovalRequest,
    AgentRunRequest,
    AgentRunDeleteResponse,
    AgentRunResponse,
)
from app.services.agentic_workflow_service import AgenticWorkflowService


router = APIRouter(
    prefix="/agentic",
    tags=["Agentic AI"],
)


@router.post(
    "/runs",
    response_model=AgentRunResponse,
    status_code=201,
)
def start_agent_run(
    request: AgentRunRequest,
    service: AgenticWorkflowService = Depends(
        get_agentic_workflow_service
    ),
):
    try:
        return service.start_run(request)

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.get(
    "/runs",
    response_model=list[AgentRunResponse],
)
def list_agent_runs(
    service: AgenticWorkflowService = Depends(
        get_agentic_workflow_service
    ),
):
    return service.list_runs()


@router.get(
    "/runs/{run_id}",
    response_model=AgentRunResponse,
)
def get_agent_run(
    run_id: str,
    service: AgenticWorkflowService = Depends(
        get_agentic_workflow_service
    ),
):
    run = service.get_run(run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Agent run not found.",
        )

    return run


@router.delete(
    "/runs/{run_id}",
    response_model=AgentRunDeleteResponse,
)
def delete_agent_run(
    run_id: str,
    _admin: dict | None = Depends(
        require_roles_when_enforced("ADMIN")
    ),
    service: AgenticWorkflowService = Depends(
        get_agentic_workflow_service
    ),
):
    try:
        service.delete_run(run_id)
        return AgentRunDeleteResponse(run_id=run_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.post(
    "/runs/{run_id}/approval",
    response_model=AgentRunResponse,
)
def decide_agent_run(
    run_id: str,
    request: AgentApprovalRequest,
    _reviewer: dict | None = Depends(
        require_roles_when_enforced("ADMIN", "DOMAIN_EXPERT")
    ),
    service: AgenticWorkflowService = Depends(
        get_agentic_workflow_service
    ),
):
    try:
        return service.approve_run(run_id, request)

    except ValueError as exc:
        status_code = (
            404 if str(exc) == "Agent run not found." else 409
        )
        raise HTTPException(
            status_code=status_code,
            detail=str(exc),
        ) from exc
