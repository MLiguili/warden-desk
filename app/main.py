"""Factory da aplicação FastAPI do Warden Desk (ADR-001)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.health import router as health_router
from app.api.library import router as library_router
from app.api.logs import router as logs_router
from app.api.media import router as media_router
from app.api.presets import router as presets_router
from app.api.session import router as session_router
from app.api.warden import router as warden_router
from app.config import Settings, get_settings
from app.db import create_db_engine, init_db
from app.logging_config import (
    configure_logging,
    install_asyncio_exception_filter,
    is_benign_disconnect_error,
)
from app.services.catalog_service import CatalogService
from app.services.media_service import MediaService

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def _app_lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Instala filtro de exceções de transporte no loop asyncio e registra ciclo de vida."""
    logger = logging.getLogger("warden_desk")
    install_asyncio_exception_filter(asyncio.get_running_loop())
    logger.info("Warden Desk iniciado (audio_dir=%s)", application.state.settings.audio_dir)
    try:
        yield
    finally:
        logger.info("Warden Desk encerrado.")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Cria e configura a instância FastAPI com logging, SQLite, catálogo, rotas e estáticos."""
    active_settings = settings or get_settings()
    effective_log_path = active_settings.log_path
    if (
        settings is not None
        and active_settings.log_path == Path("./data/warden_desk.log")
        and active_settings.db_path != Path("./data/warden_desk.db")
    ):
        effective_log_path = active_settings.db_path.parent / "warden_desk.log"

    logger = configure_logging(effective_log_path)
    engine = create_db_engine(active_settings.db_path)
    init_db(engine, active_settings)

    catalog = CatalogService(active_settings.audio_dir)
    media = MediaService(catalog)

    application = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description="API local do Sound Manager & Mothership Cockpit.",
        lifespan=_app_lifespan,
    )
    application.state.settings = active_settings
    application.state.engine = engine
    application.state.catalog = catalog
    application.state.media = media

    @application.middleware("http")
    async def handle_client_disconnects(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Trata desconexões benignas (ex.: aborto de Range streaming) sem poluir logs."""
        try:
            return await call_next(request)
        except BaseException as exc:
            if is_benign_disconnect_error(exc):
                return Response(status_code=499)
            raise

    @application.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> Response:
        """Registra stack trace completo no log e retorna envelope JSON 500 padrão."""
        if is_benign_disconnect_error(exc):
            return Response(status_code=499)
        logger.exception("Erro interno não tratado em %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": {
                    "code": "INTERNAL_ERROR",
                    "message": "Erro interno inesperado no servidor.",
                }
            },
        )

    @application.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        """Evita 404 ruidoso de navegador para `/favicon.ico`."""
        return Response(status_code=204)

    application.include_router(health_router)
    application.include_router(library_router)
    application.include_router(media_router)
    application.include_router(presets_router)
    application.include_router(session_router)
    application.include_router(warden_router)
    application.include_router(logs_router)

    if WEB_DIR.exists():
        application.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return application


app = create_app()
