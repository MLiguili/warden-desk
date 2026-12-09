"""Serviço seguro de streaming de arquivos de áudio com Range Requests (ADR-004)."""

from __future__ import annotations

from pathlib import Path

from fastapi.responses import FileResponse

from app.models.schemas import raise_api_error
from app.services.catalog_service import ASSET_ID_PATTERN, CatalogService

MIME_TYPES: dict[str, str] = {
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
}


class MediaService:
    """Resolve `asset_id` pelo catálogo e entrega mídia via `FileResponse` seguro."""

    def __init__(self, catalog: CatalogService) -> None:
        """Inicializa o serviço acoplado ao `CatalogService`."""
        self.catalog = catalog

    def build_media_response(self, asset_id: str) -> FileResponse:
        """Valida segurança de caminho e retorna `FileResponse` com suporte a Range 206."""
        if not ASSET_ID_PATTERN.match(asset_id):
            raise_api_error(
                status_code=400,
                code="INVALID_ASSET_ID",
                message=f"Identificador de asset inválido: '{asset_id}'.",
            )

        record = self.catalog.get_asset_record(asset_id)
        if record is None:
            raise_api_error(
                status_code=404,
                code="ASSET_NOT_FOUND",
                message=f"Asset '{asset_id}' não encontrado no catálogo.",
            )

        if record.path_traversal or record.resolved_path is None:
            raise_api_error(
                status_code=403,
                code="PATH_TRAVERSAL_BLOCKED",
                message=f"Acesso bloqueado por segurança para '{asset_id}'.",
            )

        base_resolved = self.catalog.audio_dir.resolve()
        resolved_path = record.resolved_path
        if not resolved_path.is_relative_to(base_resolved):
            raise_api_error(
                status_code=403,
                code="PATH_TRAVERSAL_BLOCKED",
                message=f"Caminho fora de WARDEN_AUDIO_DIR bloqueado para '{asset_id}'.",
            )

        if (
            not resolved_path.exists()
            or not resolved_path.is_file()
            or resolved_path.stat().st_size == 0
        ):
            raise_api_error(
                status_code=404,
                code="ASSET_NOT_FOUND",
                message=f"Asset '{asset_id}' ausente ou vazio no disco.",
            )

        media_type = MIME_TYPES.get(Path(resolved_path).suffix.lower(), "application/octet-stream")
        return FileResponse(
            path=resolved_path,
            media_type=media_type,
            headers={
                "Cache-Control": "public, max-age=86400",
                "Accept-Ranges": "bytes",
            },
        )
