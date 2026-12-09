"""Endpoints de diagnóstico (`/api/health`) e configuração (`/api/config`)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["system"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


class HealthResponse(BaseModel):
    """Resposta do endpoint de saúde do servidor local."""

    status: str
    app: str
    version: str
    audio_dir_exists: bool


class PublicConfigResponse(BaseModel):
    """Configurações seguras expostas ao front-end."""

    crossfade_seconds: float
    combat_crossfade_seconds: float
    audio_dir_configured: bool


@router.get("/health", response_model=HealthResponse)
def health_check(settings: SettingsDep) -> HealthResponse:
    """Verifica se a API está operacional e se a pasta de áudio existe."""
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        audio_dir_exists=settings.audio_dir.exists(),
    )


@router.get("/config", response_model=PublicConfigResponse)
def public_config(settings: SettingsDep) -> PublicConfigResponse:
    """Expõe parâmetros de reprodução configurados no `.env` para a UI."""
    return PublicConfigResponse(
        crossfade_seconds=settings.crossfade_seconds,
        combat_crossfade_seconds=settings.combat_crossfade_seconds,
        audio_dir_configured=settings.audio_dir.exists(),
    )
