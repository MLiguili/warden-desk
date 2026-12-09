"""Testes básicos do esqueleto FastAPI (A6)."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_returns_ok() -> None:
    """Garante que `/api/health` responde HTTP 200 com payload esperado."""
    client = TestClient(create_app())
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "Warden Desk"
    assert "audio_dir_exists" in body


def test_static_index_is_served() -> None:
    """Garante que `/` serve a página estática HTML do front-end."""
    client = TestClient(create_app())
    response = client.get("/")

    assert response.status_code == 200
    assert "WARDEN DESK" in response.text
