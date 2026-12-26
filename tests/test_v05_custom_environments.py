"""Testes de ambientes personalizados e proteção do `library.yaml` (Issue #15)."""

from __future__ import annotations

from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.config import Settings
from app.logging_config import close_log_handlers
from app.main import create_app


def _build_env_audio_dir(base_dir: Path) -> Path:
    """Cria biblioteca mínima com ambientes, variantes, camadas e elementos."""
    for sub in ("ambience", "variants", "elements", "layers"):
        (base_dir / sub).mkdir(parents=True, exist_ok=True)
    for rel in (
        "ambience/hull.ogg",
        "variants/hull_alert.ogg",
        "elements/vent.ogg",
        "layers/drip.ogg",
    ):
        (base_dir / rel).write_bytes(b"OggS" + b"A" * 256)

    manifest = {
        "schema_version": 1,
        "environments": [
            {
                "id": "cargo_ship",
                "name": "Cargueiro Industrial",
                "category": "ship",
                "variants": {"normal": "amb_hull"},
                "elements": [],
            }
        ],
        "assets": [
            {
                "id": "amb_hull",
                "title": "Hull",
                "file": "ambience/hull.ogg",
                "type": "ambience",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
            {
                "id": "var_hull_alert",
                "title": "Hull Alert",
                "file": "variants/hull_alert.ogg",
                "type": "variant",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
            {
                "id": "elem_vent",
                "title": "Ventilação",
                "file": "elements/vent.ogg",
                "type": "element",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
            {
                "id": "layer_drip",
                "title": "Goteira",
                "file": "layers/drip.ogg",
                "type": "layer",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
        ],
    }
    (base_dir / "library.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return base_dir


def test_custom_environments_crud_merge_reload_and_session_persistence(tmp_path: Path) -> None:
    """Valida CRUD completo, merge em `/api/library`, reload e persistência pós-F5."""
    audio_dir = _build_env_audio_dir(tmp_path / "audio")
    db_path = tmp_path / "custom_env.db"
    app = create_app(Settings(audio_dir=audio_dir, db_path=db_path))

    try:
        client = TestClient(app)

        # 1. Criar ambiente personalizado
        created = client.post(
            "/api/library/environments",
            json={
                "name": "Hangar Inundado",
                "category": "custom",
                "variants": {"normal": "amb_hull", "emergency": "var_hull_alert"},
                "elements": [
                    {"name": "Goteira", "asset_id": "layer_drip", "default_gain": 0.6},
                    {"name": "Vent", "asset_id": "elem_vent", "default_gain": 0.7},
                ],
            },
        )
        assert created.status_code == 201
        env = created.json()
        env_id = env["id"]
        assert env["is_custom"] is True
        assert env["category"] == "custom"
        assert env["variants"]["normal"] == "amb_hull"
        assert env["variants"]["emergency"] == "var_hull_alert"
        assert len(env["elements"]) == 2

        # 2. Mesclado automaticamente em GET /api/library e GET /api/library/environments
        lib = client.get("/api/library").json()
        ids_in_lib = {e["id"]: e for e in lib["environments"]}
        assert "cargo_ship" in ids_in_lib
        assert ids_in_lib["cargo_ship"]["is_custom"] is False
        assert env_id in ids_in_lib
        assert ids_in_lib[env_id]["is_custom"] is True

        custom_only = client.get("/api/library/environments?category=custom").json()
        assert [e["id"] for e in custom_only] == [env_id]

        # 3. Sobrevive a POST /api/library/reload
        assert client.post("/api/library/reload").status_code == 200
        after_reload = client.get("/api/library/environments").json()
        assert any(e["id"] == env_id and e["is_custom"] for e in after_reload)

        # 4. Sessão apontando para ambiente customizado não sofre fallback
        put_state = client.put(
            "/api/session-state",
            json={
                "mood_zone_id": "silence",
                "combat_mode": False,
                "environment_id": env_id,
                "variant_key": "emergency",
                "intensity": 0.75,
                "active_element_ids": [env["elements"][0]["id"]],
                "active_layers": [],
            },
        )
        assert put_state.status_code == 200
        restored = client.get("/api/session-state").json()
        assert restored["environment_id"] == env_id
        assert restored["variant_key"] == "emergency"
        assert restored["fallback_notes"] == []

        # 5. Atualizar ambiente personalizado
        updated = client.put(
            f"/api/library/environments/{env_id}",
            json={
                "name": "Hangar Despressurizado",
                "category": "station",
                "variants": {"normal": "layer_drip"},
                "elements": [],
            },
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Hangar Despressurizado"
        assert updated.json()["category"] == "station"
        assert updated.json()["variants"] == {"normal": "layer_drip"}

        # 6. Excluir ambiente personalizado
        assert client.delete(f"/api/library/environments/{env_id}").status_code == 204
        remaining = client.get("/api/library/environments").json()
        assert all(e["id"] != env_id for e in remaining)
    finally:
        app.state.engine.dispose()
        close_log_handlers()


def test_custom_environments_protect_manifest_and_validate_inputs(tmp_path: Path) -> None:
    """Protege ambientes do `library.yaml` (409) e valida `normal`/assets/limite 5."""
    audio_dir = _build_env_audio_dir(tmp_path / "audio")
    db_path = tmp_path / "custom_env_guard.db"
    app = create_app(Settings(audio_dir=audio_dir, db_path=db_path))

    try:
        client = TestClient(app)

        # Editar ou excluir ambiente vindo do library.yaml -> 409 Conflict
        edit_yaml = client.put(
            "/api/library/environments/cargo_ship",
            json={"name": "Hack", "category": "ship", "variants": {"normal": "amb_hull"}},
        )
        assert edit_yaml.status_code == 409
        del_yaml = client.delete("/api/library/environments/cargo_ship")
        assert del_yaml.status_code == 409

        # Inexistente -> 404
        assert client.delete("/api/library/environments/nao_existe").status_code == 404

        # Variante normal obrigatória -> 422
        missing_normal = client.post(
            "/api/library/environments",
            json={
                "name": "Sem Base",
                "category": "custom",
                "variants": {"emergency": "var_hull_alert"},
            },
        )
        assert missing_normal.status_code == 422

        # Asset inexistente -> 422
        bad_asset = client.post(
            "/api/library/environments",
            json={
                "name": "Asset Inválido",
                "category": "custom",
                "variants": {"normal": "nao_existe"},
            },
        )
        assert bad_asset.status_code == 422

        # Máximo de 5 elementos -> 422
        too_many_elems = client.post(
            "/api/library/environments",
            json={
                "name": "Muitos Elementos",
                "category": "custom",
                "variants": {"normal": "amb_hull"},
                "elements": [
                    {"name": f"E{i}", "asset_id": "elem_vent", "default_gain": 0.5}
                    for i in range(6)
                ],
            },
        )
        assert too_many_elems.status_code == 422
    finally:
        app.state.engine.dispose()
        close_log_handlers()
