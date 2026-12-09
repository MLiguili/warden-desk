"""Endpoint de coleta de logs do navegador (`/api/logs/client`) — Issue #3."""

from __future__ import annotations

import logging
import time
from collections import deque

from fastapi import APIRouter, Request, status

from app.models.schemas import ClientLogRequest, ClientLogResponse, raise_api_error

router = APIRouter(prefix="/api/logs", tags=["observability"])

MAX_CLIENT_LOGS_PER_MIN = 60
RATE_WINDOW_SECONDS = 60.0


@router.post("/client", response_model=ClientLogResponse, status_code=status.HTTP_202_ACCEPTED)
def ingest_client_log(payload: ClientLogRequest, request: Request) -> ClientLogResponse:
    """Registra erros de JS/Web Audio enviados pelo navegador em `data/warden_desk.log`."""
    timestamps: deque[float] | None = getattr(request.app.state, "client_log_timestamps", None)
    if timestamps is None:
        timestamps = deque()
        request.app.state.client_log_timestamps = timestamps

    now = time.monotonic()
    while timestamps and (now - timestamps[0]) > RATE_WINDOW_SECONDS:
        timestamps.popleft()

    if len(timestamps) >= MAX_CLIENT_LOGS_PER_MIN:
        raise_api_error(
            status_code=429,
            code="RATE_LIMITED",
            message="Limite de logs do cliente por minuto excedido.",
        )
    timestamps.append(now)

    app_logger = logging.getLogger("warden_desk")
    level_map = {
        "error": logging.ERROR,
        "warn": logging.WARNING,
        "info": logging.INFO,
    }
    log_level = level_map[payload.level]
    stack_suffix = f" | stack={payload.stack}" if payload.stack else ""
    url_part = payload.url or "-"
    app_logger.log(
        log_level,
        "[CLIENT] source=%s url=%s msg=%s%s",
        payload.source,
        url_part,
        payload.message,
        stack_suffix,
    )
    return ClientLogResponse(accepted=True)
