
import logging

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import (
    get_current_user,
    get_provider_config_service,
)
from app.schemas.provider_config import (
    ProviderConfigRequest,
    ProviderConfigResponse,
    ProviderConnectionTestRequest,
    ProviderConnectionTestResponse,
)
from app.services.ai.provider_config_service import (
    ProviderConfigService,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/ai/provider-config",
    tags=["AI Provider Configuration"],
)


@router.get(
    "",
    response_model=ProviderConfigResponse,
)
def get_provider_configuration(
    current_user: dict = Depends(get_current_user),
    service: ProviderConfigService = Depends(
        get_provider_config_service
    ),
):
    """Return the current user's provider configuration."""
    try:
        return service.get_config(current_user["user_id"])
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.put(
    "",
    response_model=ProviderConfigResponse,
)
def save_provider_configuration(
    request: ProviderConfigRequest,
    current_user: dict = Depends(get_current_user),
    service: ProviderConfigService = Depends(
        get_provider_config_service
    ),
):
    """Save the current user's provider configuration."""
    try:
        return service.save_config(
            user_id=current_user["user_id"],
            provider=request.provider,
            provider_name=request.provider_name,
            protocol=request.protocol,
            model=request.model,
            endpoint_url=request.endpoint_url,
            api_key=(
                request.api_key.get_secret_value()
                if request.api_key
                else None
            ),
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


@router.post(
    "/test",
    response_model=ProviderConnectionTestResponse,
)
async def test_provider_connection(
    request: ProviderConnectionTestRequest,
    current_user: dict = Depends(get_current_user),
    service: ProviderConfigService = Depends(
        get_provider_config_service
    ),
):
    """Test provider connectivity using new or saved credentials."""

    try:
        return await service.test_connection(
            user_id=current_user["user_id"],
            provider=request.provider,
            provider_name=request.provider_name,
            protocol=request.protocol,
            model=request.model,
            endpoint_url=request.endpoint_url,
            api_key=(
                request.api_key.get_secret_value()
                if request.api_key
                else None
            ),
        )
    except UnicodeEncodeError:
        logger.exception(
            "Unicode encoding failure during AI provider connection test"
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "A character encoding error occurred during the "
                "connection test. Check backend logs."
            ),
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        logger.exception(
            "AI provider connection test failed"
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception:
        logger.exception(
            "Unexpected error during AI provider connection test"
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected error during the AI provider connection test.",
        )
