"""Factory da aplicação FastAPI do Warden Desk (ADR-001)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.health import router as health_router
from app.api.library import router as library_router
from app.api.media import router as media_router
from app.api.presets import router as presets_router
from app.api.session import router as session_router
from app.api.warden import router as warden_router
from app.config import Settings, get_settings
from app.db import create_db_engine, init_db
from app.services.catalog_service import CatalogService
from app.services.media_service import MediaService

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Cria e configura a instância FastAPI com banco SQLite, catálogo, rotas e estáticos."""
    active_settings = settings or get_settings()
    engine = create_db_engine(active_settings.db_path)
    init_db(engine, active_settings)

    catalog = CatalogService(active_settings.audio_dir)
    media = MediaService(catalog)

    application = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="API local do Sound Manager & Mothership Cockpit.",
    )
    application.state.settings = active_settings
    application.state.engine = engine
    application.state.catalog = catalog
    application.state.media = media

    application.include_router(health_router)
    application.include_router(library_router)
    application.include_router(media_router)
    application.include_router(presets_router)
    application.include_router(session_router)
    application.include_router(warden_router)

    if WEB_DIR.exists():
        application.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return application


app = create_app()
