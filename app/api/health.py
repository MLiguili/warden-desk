"""Endpoints de diagnóstico (`/api/health`) e configuração (`/api/config`)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlmodel import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models.db_models import AppPreferences, utc_now
from app.models.schemas import (
    ConfigPatchRequest,
    HealthResponse,
    PublicConfigResponse,
)

router = APIRouter(prefix="/api", tags=["system"])
SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]


def _get_runtime_settings(request: Request, fallback: Settings) -> Settings:
    """Obtém as configurações ativas da instância FastAPI ou fallback padrão."""
    return getattr(request.app.state, "settings", fallback)


@router.get("/health", response_model=HealthResponse)
def health_check(
    request: Request,
    settings: SettingsDep,
    session: SessionDep,
) -> HealthResponse:
    """Verifica se a API, a pasta de áudio e o banco SQLite estão operacionais."""
    active_settings = _get_runtime_settings(request, settings)
    audio_exists = active_settings.audio_dir.exists()
    db_ok = True
    try:
        session.exec(text("SELECT 1"))
    except Exception:
        db_ok = False

    catalog = getattr(request.app.state, "catalog", None)
    report = catalog.get_validation_report() if catalog else None
    audio_dir_ok = bool(audio_exists and report and report.manifest_found)

    return HealthResponse(
        status="ok",
        app=active_settings.app_name,
        version=active_settings.app_version,
        audio_dir_exists=audio_exists,
        audio_dir_ok=audio_dir_ok,
        db_ok=db_ok,
    )


@router.get("/config", response_model=PublicConfigResponse)
def public_config(
    request: Request,
    settings: SettingsDep,
    session: SessionDep,
) -> PublicConfigResponse:
    """Expõe parâmetros de reprodução persistidos e pasta de áudio somente leitura."""
    active_settings = _get_runtime_settings(request, settings)
    prefs = session.get(AppPreferences, 1)
    return PublicConfigResponse(
        crossfade_seconds=(prefs.crossfade_seconds if prefs else active_settings.crossfade_seconds),
        combat_crossfade_seconds=(
            prefs.combat_crossfade_seconds if prefs else active_settings.combat_crossfade_seconds
        ),
        stinger_duck_enabled=(
            prefs.stinger_duck_enabled if prefs else active_settings.stinger_duck_enabled
        ),
        audio_dir_configured=active_settings.audio_dir.exists(),
        audio_dir_display=str(active_settings.audio_dir),
    )


@router.patch("/config", response_model=PublicConfigResponse)
def update_config(
    payload: ConfigPatchRequest,
    request: Request,
    settings: SettingsDep,
    session: SessionDep,
) -> PublicConfigResponse:
    """Atualiza e persiste configurações editáveis do modal T7 no SQLite."""
    active_settings = _get_runtime_settings(request, settings)
    prefs = session.get(AppPreferences, 1)
    if not prefs:
        prefs = AppPreferences(
            id=1,
            crossfade_seconds=active_settings.crossfade_seconds,
            combat_crossfade_seconds=active_settings.combat_crossfade_seconds,
            stinger_duck_enabled=active_settings.stinger_duck_enabled,
        )
        session.add(prefs)

    if payload.crossfade_seconds is not None:
        prefs.crossfade_seconds = payload.crossfade_seconds
    if payload.combat_crossfade_seconds is not None:
        prefs.combat_crossfade_seconds = payload.combat_crossfade_seconds
    if payload.stinger_duck_enabled is not None:
        prefs.stinger_duck_enabled = payload.stinger_duck_enabled
    prefs.updated_at = utc_now()

    session.add(prefs)
    session.commit()
    session.refresh(prefs)

    return PublicConfigResponse(
        crossfade_seconds=prefs.crossfade_seconds,
        combat_crossfade_seconds=prefs.combat_crossfade_seconds,
        stinger_duck_enabled=prefs.stinger_duck_enabled,
        audio_dir_configured=active_settings.audio_dir.exists(),
        audio_dir_display=str(active_settings.audio_dir),
    )
