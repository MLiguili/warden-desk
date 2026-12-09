"""Testes básicos do esqueleto FastAPI, `/api/health` e `/api/config`."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_endpoint_returns_ok(tmp_path: Path) -> None:
    """Garante que `/api/health` responde HTTP 200 com status do banco e áudio."""
    settings = Settings(
        audio_dir=tmp_path / "audio",
        db_path=tmp_path / "warden.db",
    )
    app = create_app(settings)
    try:
        client = TestClient(app)
        response = client.get("/api/health")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["app"] == "Warden Desk"
        assert body["db_ok"] is True
        assert body["audio_dir_exists"] is False
    finally:
        app.state.engine.dispose()


def test_config_get_and_patch_persists_preferences(tmp_path: Path) -> None:
    """Valida leitura e atualização persistida de configurações via `/api/config`."""
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    settings = Settings(
        audio_dir=audio_dir,
        db_path=tmp_path / "warden.db",
    )
    app = create_app(settings)
    try:
        client = TestClient(app)
        get_res = client.get("/api/config")
        assert get_res.status_code == 200
        assert get_res.json()["crossfade_seconds"] == 3.0
        assert get_res.json()["stinger_duck_enabled"] is True

        patch_res = client.patch(
            "/api/config",
            json={
                "crossfade_seconds": 3.5,
                "combat_crossfade_seconds": 0.9,
                "stinger_duck_enabled": False,
            },
        )
        assert patch_res.status_code == 200
        updated = patch_res.json()
        assert updated["crossfade_seconds"] == 3.5
        assert updated["combat_crossfade_seconds"] == 0.9
        assert updated["stinger_duck_enabled"] is False

        invalid_res = client.patch("/api/config", json={"crossfade_seconds": 9.0})
        assert invalid_res.status_code == 422
    finally:
        app.state.engine.dispose()


def test_static_index_is_served(tmp_path: Path) -> None:
    """Garante que `/` serve a página estática HTML do front-end."""
    settings = Settings(
        audio_dir=tmp_path / "audio",
        db_path=tmp_path / "warden.db",
    )
    app = create_app(settings)
    try:
        client = TestClient(app)
        response = client.get("/")

        assert response.status_code == 200
        assert "WARDEN DESK" in response.text
    finally:
        app.state.engine.dispose()
