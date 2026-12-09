"""Configuração centralizada de logging rotativo e filtros de desconexão (Issue #3)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
LOG_DATEFMT = "%Y-%m-%dT%H:%M:%S%z"
TARGET_LOGGER_NAMES = ("warden_desk", "uvicorn", "uvicorn.error", "uvicorn.access")

_active_handlers: list[RotatingFileHandler] = []


class _WardenRotatingFileHandler(RotatingFileHandler):
    """Subclasse marcadora para identificar e reciclar handlers criados pelo app."""


def close_log_handlers() -> None:
    """Fecha e remove os handlers rotativos ativos dos loggers monitorados."""
    for logger_name in TARGET_LOGGER_NAMES:
        target_logger = logging.getLogger(logger_name)
        for handler in list(target_logger.handlers):
            if isinstance(handler, _WardenRotatingFileHandler):
                target_logger.removeHandler(handler)
    while _active_handlers:
        handler = _active_handlers.pop()
        with contextlib.suppress(Exception):
            handler.close()


def configure_logging(log_path: Path) -> logging.Logger:
    """Configura `RotatingFileHandler` (2 MB x 3 backups) em `log_path` com data ISO-8601."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    close_log_handlers()

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATEFMT)
    file_handler = _WardenRotatingFileHandler(
        filename=str(log_path),
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    _active_handlers.append(file_handler)

    for logger_name in TARGET_LOGGER_NAMES:
        target_logger = logging.getLogger(logger_name)
        target_logger.setLevel(logging.INFO)
        target_logger.addHandler(file_handler)

    app_logger = logging.getLogger("warden_desk")
    app_logger.propagate = True
    return app_logger


def is_benign_disconnect_error(exc: BaseException | None, context_msg: str = "") -> bool:
    """Identifica desconexões normais de cliente no streaming (ex.: WinError 10054 no Windows)."""
    if exc is not None:
        if isinstance(exc, BrokenPipeError):
            return True
        if isinstance(exc, ConnectionResetError):
            winerr = getattr(exc, "winerror", None)
            if winerr in (None, 10054, 10053):
                return True
        exc_name = type(exc).__name__
        if exc_name == "ClientDisconnect":
            return True
    msg_lower = context_msg.lower()
    return "_call_connection_lost" in msg_lower and "connectionreseterror" in msg_lower


def install_asyncio_exception_filter(loop: asyncio.AbstractEventLoop) -> None:
    """Filtra `ConnectionResetError` (`WinError 10054`) no event loop Windows/Proactor."""
    previous_handler = loop.get_exception_handler()
    app_logger = logging.getLogger("warden_desk")

    def _custom_exception_handler(
        active_loop: asyncio.AbstractEventLoop,
        context: dict[str, Any],
    ) -> None:
        """Ignora desconexões benignas de transporte e delega demais erros ao log."""
        exc = context.get("exception")
        message = str(context.get("message") or "")
        if is_benign_disconnect_error(exc, message):
            return
        app_logger.error("Erro assíncrono no event loop: %s", message, exc_info=exc)
        if previous_handler is not None:
            previous_handler(active_loop, context)
        else:
            active_loop.default_exception_handler(context)

    loop.set_exception_handler(_custom_exception_handler)
