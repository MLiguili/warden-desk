"""Testes de observabilidade: logging rotativo, handler 500, /api/logs/client e filtros Windows."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.config import Settings
from app.logging_config import (
    close_log_handlers,
    install_asyncio_exception_filter,
    is_benign_disconnect_error,
)
from app.main import create_app


def test_rotating_log_and_global_exception_handler(tmp_path: Path) -> None:
    """Valida gravação em arquivo de log e resposta 500 `INTERNAL_ERROR` com stack trace."""
    log_file = tmp_path / "logs" / "warden_desk.log"
    app = create_app(
        Settings(
            audio_dir=tmp_path / "audio",
            db_path=tmp_path / "warden.db",
            log_path=log_file,
        )
    )
    try:

        def _boom() -> None:
            raise RuntimeError("Falha simulada no endpoint")

        boom_route = APIRoute("/api/_test/boom", endpoint=_boom, methods=["GET"])
        app.router.routes.insert(0, boom_route)

        client = TestClient(app, raise_server_exceptions=False)
        res = client.get("/api/_test/boom")
        assert res.status_code == 500
        assert res.json() == {
            "detail": {
                "code": "INTERNAL_ERROR",
                "message": "Erro interno inesperado no servidor.",
            }
        }

        fav_res = client.get("/favicon.ico")
        assert fav_res.status_code == 204

        log_text = log_file.read_text(encoding="utf-8")
        assert "Erro interno não tratado em GET /api/_test/boom" in log_text
        assert "Falha simulada no endpoint" in log_text
    finally:
        app.state.engine.dispose()
        close_log_handlers()


def test_client_log_endpoint_records_prefix_and_enforces_rate_limit(tmp_path: Path) -> None:
    """Valida `POST /api/logs/client` gravando `[CLIENT]` e limite de 60 req/min."""
    log_file = tmp_path / "warden_desk.log"
    app = create_app(
        Settings(
            audio_dir=tmp_path / "audio",
            db_path=tmp_path / "warden.db",
            log_path=log_file,
        )
    )
    try:
        client = TestClient(app)
        res = client.post(
            "/api/logs/client",
            json={
                "level": "error",
                "source": "window.onerror",
                "message": "Uncaught TypeError em teste",
                "stack": "Error: teste\n    at main.js:10:5",
                "url": "/",
            },
        )
        assert res.status_code == 202
        assert res.json() == {"accepted": True}

        log_text = log_file.read_text(encoding="utf-8")
        assert "[CLIENT]" in log_text
        assert "Uncaught TypeError em teste" in log_text

        bad = client.post("/api/logs/client", json={"message": ""})
        assert bad.status_code == 422

        for _ in range(59):
            ok_more = client.post("/api/logs/client", json={"message": "ping"})
            assert ok_more.status_code == 202

        limited = client.post("/api/logs/client", json={"message": "overflow"})
        assert limited.status_code == 429
        assert limited.json()["detail"]["code"] == "RATE_LIMITED"
    finally:
        app.state.engine.dispose()
        close_log_handlers()


def test_benign_disconnect_filter_ignores_winerror_10054() -> None:
    """Garante que `ConnectionResetError` 10054 é ignorado pelo filtro de event loop."""
    win_err = ConnectionResetError("Conexão fechada pelo host remoto")
    win_err.winerror = 10054
    assert is_benign_disconnect_error(win_err, "_ProactorBasePipeTransport._call_connection_lost")

    loop = asyncio.new_event_loop()
    captured: list[dict] = []
    try:
        loop.set_exception_handler(lambda _l, ctx: captured.append(ctx))
        install_asyncio_exception_filter(loop)

        loop.call_exception_handler(
            {"message": "_ProactorBasePipeTransport._call_connection_lost", "exception": win_err}
        )
        assert captured == []

        real_err = ValueError("Erro real")
        loop.call_exception_handler({"message": "Erro real no loop", "exception": real_err})
        assert len(captured) == 1
        assert captured[0]["exception"] is real_err
    finally:
        loop.close()
