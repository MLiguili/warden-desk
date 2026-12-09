"""Entrypoint CLI (`uv run warden-desk`) para subir o servidor local com 1 comando."""

from __future__ import annotations

import argparse
import asyncio
import threading
import time
import webbrowser

import uvicorn

from app.config import get_settings
from app.logging_config import close_log_handlers, configure_logging


def _open_browser_delayed(url: str, delay_sec: float = 0.8) -> None:
    """Aguarda brevemente o bind do Uvicorn e abre o navegador padrão."""
    time.sleep(delay_sec)
    webbrowser.open(url)


def parse_args() -> argparse.Namespace:
    """Interpreta flags opcionais da linha de comando."""
    parser = argparse.ArgumentParser(description="Inicia o servidor local do Warden Desk.")
    parser.add_argument("--no-browser", action="store_true", help="Não abre o navegador.")
    parser.add_argument("--reload", action="store_true", help="Ativa hot-reload de dev.")
    return parser.parse_args()


def main() -> None:
    """Sobe o Uvicorn com as configurações do `.env` e encerramento limpo."""
    args = parse_args()
    settings = get_settings()
    logger = configure_logging(settings.log_path)

    reload_enabled = args.reload or settings.reload
    should_open = settings.auto_open_browser and not args.no_browser

    url = f"http://{settings.host}:{settings.port}"
    if should_open:
        threading.Thread(target=_open_browser_delayed, args=(url,), daemon=True).start()

    try:
        uvicorn.run(
            "app.main:app",
            host=settings.host,
            port=settings.port,
            reload=reload_enabled,
        )
    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.info("Servidor interrompido pelo usuário (CTRL+C).")
    finally:
        close_log_handlers()


if __name__ == "__main__":
    main()
