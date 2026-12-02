"""
Router de administración para control de pantallas LED mediante VNNOX Open API.
"""
import logging
from typing import Annotated, List, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.dependencies import get_current_active_user
from app.services.vnnox_service import VnnoxApiError, VnnoxConfigError, VnnoxService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/admin/vnnox",
    tags=["VNNOX"],
    dependencies=[Depends(get_current_active_user)],
)


class ScreenStatusRequest(BaseModel):
    player_ids: List[str] = Field(..., min_length=1, description="IDs de reproductores VNNOX")
    status: Literal["OPEN", "CLOSE"] = Field(
        ...,
        description="OPEN = Normal (encendida), CLOSE = Suspendido (apagada/blackout)",
    )


@router.get("/players")
async def list_vnnox_players(
    current_user: Annotated[dict, Depends(get_current_active_user)],
):
    """Lista todas las pantallas registradas en VNNOX y su estado de conexión."""
    try:
        data = await VnnoxService.get_players()
        return {
            "success": True,
            "configured": True,
            **data,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except VnnoxApiError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        )


@router.post("/screen-status")
async def control_vnnox_screen_status(
    request: ScreenStatusRequest,
    current_user: Annotated[dict, Depends(get_current_active_user)],
):
    """Envía comando en tiempo real Normal (OPEN) o Suspendido (CLOSE) a pantallas VNNOX."""
    username = getattr(current_user, "username", None) or (
        current_user.get("username") if isinstance(current_user, dict) else "operator"
    )
    logger.info(
        "[VNNOX] Usuario '%s' solicitó screen-status=%s para %d pantalla(s): %s",
        username,
        request.status,
        len(request.player_ids),
        request.player_ids,
    )

    try:
        result = await VnnoxService.set_screen_status(
            player_ids=request.player_ids,
            status=request.status,
        )
        action_label = "encendidas (Normal)" if request.status == "OPEN" else "suspendidas (Apagadas)"
        return {
            "success": True,
            "message": f"Comando enviado: {len(request.player_ids)} pantalla(s) {action_label}",
            **result,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except VnnoxApiError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        )
