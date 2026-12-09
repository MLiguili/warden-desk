"""Endpoint de streaming seguro de arquivos de áudio (`/api/media/{asset_id}`)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from app.services.media_service import MediaService

router = APIRouter(prefix="/api/media", tags=["media"])


def get_media_service(request: Request) -> MediaService:
    """Obtém a instância compartilhada de `MediaService` da aplicação."""
    return request.app.state.media


MediaDep = Annotated[MediaService, Depends(get_media_service)]


@router.get("/{asset_id:path}")
def stream_media(asset_id: str, media_service: MediaDep) -> FileResponse:
    """Entrega o arquivo de áudio associado a `asset_id` com suporte a Range Requests."""
    return media_service.build_media_response(asset_id)
