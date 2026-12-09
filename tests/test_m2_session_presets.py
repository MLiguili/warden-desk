"""Testes da Milestone 2 Backend: presets, session-state e favoritos."""

from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.config import Settings
from app.logging_config import close_log_handlers
from app.main import create_app


def _build_m2_audio_dir(base_dir: Path) -> Path:
    """Cria pasta de áudio mínima para testar favoritos em ambientes e SFX."""
    (base_dir / "ambience").mkdir(parents=True)
    (base_dir / "sfx").mkdir(parents=True)
    (base_dir / "ambience" / "hull.ogg").write_bytes(b"OggS" + b"A" * 256)
    (base_dir / "sfx" / "ping.ogg").write_bytes(b"OggS" + b"S" * 256)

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
                "id": "sfx_ping",
                "title": "Ping",
                "file": "sfx/ping.ogg",
                "type": "sfx",
                "category": "ship_mech",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
        ],
    }
    (base_dir / "library.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return base_dir


def test_presets_crud_duplicate_reorder_and_404(tmp_path: Path) -> None:
    """Valida criação, atualização, duplicação, reordenação e remoção de presets."""
    audio_dir = _build_m2_audio_dir(tmp_path / "audio")
    app = create_app(Settings(audio_dir=audio_dir, db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)

        p1 = client.post(
            "/api/presets",
            json={
                "name": "01. Doca de Carga",
                "mood_zone_id": "mystery",
                "environment_id": "cargo_ship",
                "scene_objective": "Restaurar energia",
                "scene_threat_clock": "3 turnos",
            },
        )
        assert p1.status_code == 201
        id1 = p1.json()["id"]

        p2 = client.post(
            "/api/presets", json={"name": "02. Corredor Escuro", "mood_zone_id": "panic"}
        )
        assert p2.status_code == 201
        id2 = p2.json()["id"]

        dup = client.post(f"/api/presets/{id1}/duplicate")
        assert dup.status_code == 201
        id3 = dup.json()["id"]
        assert "Cópia" in dup.json()["name"]

        upd = client.put(
            f"/api/presets/{id1}",
            json={"name": "01. Doca Revisada", "combat_mode": True},
        )
        assert upd.status_code == 200
        assert upd.json()["name"] == "01. Doca Revisada"
        assert upd.json()["combat_mode"] is True

        reorder = client.patch("/api/presets/reorder", json={"ordered_ids": [id3, id2, id1]})
        assert reorder.status_code == 200
        assert [item["id"] for item in reorder.json()] == [id3, id2, id1]

        listed = client.get("/api/presets")
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()] == [id3, id2, id1]

        deleted = client.delete(f"/api/presets/{id2}")
        assert deleted.status_code == 204
        assert client.delete(f"/api/presets/{id2}").status_code == 404
        assert client.put("/api/presets/inexistente", json={"name": "X"}).status_code == 404
    finally:
        app.state.engine.dispose()


def test_session_state_put_patch_increments_version(tmp_path: Path) -> None:
    """Valida GET/PUT/PATCH em `/api/session-state` com incremento de `version`."""
    audio_dir = _build_m2_audio_dir(tmp_path / "audio")
    app = create_app(Settings(audio_dir=audio_dir, db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)

        initial = client.get("/api/session-state")
        assert initial.status_code == 200
        assert initial.json()["version"] == 1
        assert initial.json()["mood_zone_id"] == "silence"

        put_res = client.put(
            "/api/session-state",
            json={
                "mood_zone_id": "horror",
                "combat_mode": False,
                "environment_id": "cargo_ship",
                "variant_key": "emergency",
                "intensity": 0.9,
                "active_element_ids": [],
                "active_layers": [],
                "volumes": {"master": 0.8, "music": 0.7, "ambience": 0.6, "sfx": 0.9},
            },
        )
        assert put_res.status_code == 200
        assert put_res.json()["version"] == 2
        assert put_res.json()["mood_zone_id"] == "horror"

        patch_res = client.patch("/api/session-state", json={"is_panic_muted": True})
        assert patch_res.status_code == 200
        assert patch_res.json()["version"] == 3
        assert patch_res.json()["is_panic_muted"] is True
        assert patch_res.json()["mood_zone_id"] == "horror"
    finally:
        app.state.engine.dispose()


def test_favorites_persist_and_reflect_in_library(tmp_path: Path) -> None:
    """Valida marcação/desmarcação de favoritos em ambientes e SFX."""
    audio_dir = _build_m2_audio_dir(tmp_path / "audio")
    app = create_app(Settings(audio_dir=audio_dir, db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)

        assert (
            client.put(
                "/api/library/favorites/environment/cargo_ship", json={"is_favorite": True}
            ).status_code
            == 200
        )
        assert (
            client.put(
                "/api/library/favorites/sfx/sfx_ping", json={"is_favorite": True}
            ).status_code
            == 200
        )

        envs = client.get("/api/library/environments?favorite=true").json()
        assert len(envs) == 1 and envs[0]["id"] == "cargo_ship"

        sfx = client.get("/api/library/sfx?favorite=true").json()
        assert len(sfx) == 1 and sfx[0]["id"] == "sfx_ping"

        assert (
            client.put(
                "/api/library/favorites/sfx/sfx_ping", json={"is_favorite": False}
            ).status_code
            == 200
        )
        assert client.get("/api/library/sfx?favorite=true").json() == []

        invalid = client.put("/api/library/favorites/music/x", json={"is_favorite": True})
        assert invalid.status_code == 422
    finally:
        app.state.engine.dispose()


def test_session_state_fallback_when_audio_library_changes(tmp_path: Path) -> None:
    """Garante fallback seguro no `GET /api/session-state` ao trocar `WARDEN_AUDIO_DIR` (#2)."""
    db_path = tmp_path / "warden.db"

    kit_a = tmp_path / "kit_a"
    (kit_a / "music").mkdir(parents=True)
    (kit_a / "ambience").mkdir(parents=True)
    (kit_a / "elements").mkdir(parents=True)
    (kit_a / "layers").mkdir(parents=True)
    (kit_a / "sfx").mkdir(parents=True)
    (kit_a / "music" / "m_a.ogg").write_bytes(b"OggS" + b"M" * 128)
    (kit_a / "ambience" / "a_a.ogg").write_bytes(b"OggS" + b"A" * 128)
    (kit_a / "elements" / "e_a.ogg").write_bytes(b"OggS" + b"E" * 128)
    (kit_a / "layers" / "l_a.ogg").write_bytes(b"OggS" + b"L" * 128)
    (kit_a / "sfx" / "st_a.ogg").write_bytes(b"OggS" + b"S" * 128)
    (kit_a / "library.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "environments": [
                    {
                        "id": "env_a",
                        "name": "Ambiente A",
                        "category": "ship",
                        "variants": {"normal": "amb_a", "emergency": "amb_a"},
                        "elements": [{"id": "elem_a", "name": "Vapor", "asset_id": "elem_asset_a"}],
                    }
                ],
                "assets": [
                    {
                        "id": "music_a",
                        "title": "Music A",
                        "file": "music/m_a.ogg",
                        "type": "music",
                        "zone_id": "horror",
                        "credit": {"author": "A", "source_url": "U", "license": "CC0"},
                    },
                    {
                        "id": "amb_a",
                        "title": "Amb A",
                        "file": "ambience/a_a.ogg",
                        "type": "ambience",
                        "credit": {"author": "A", "source_url": "U", "license": "CC0"},
                    },
                    {
                        "id": "elem_asset_a",
                        "title": "Elem A",
                        "file": "elements/e_a.ogg",
                        "type": "element",
                        "credit": {"author": "A", "source_url": "U", "license": "CC0"},
                    },
                    {
                        "id": "layer_a",
                        "title": "Layer A",
                        "file": "layers/l_a.ogg",
                        "type": "layer",
                        "credit": {"author": "A", "source_url": "U", "license": "CC0"},
                    },
                    {
                        "id": "stinger_a",
                        "title": "Stinger A",
                        "file": "sfx/st_a.ogg",
                        "type": "stinger",
                        "credit": {"author": "A", "source_url": "U", "license": "CC0"},
                    },
                ],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    kit_b = tmp_path / "kit_b"
    (kit_b / "ambience").mkdir(parents=True)
    (kit_b / "sfx").mkdir(parents=True)
    (kit_b / "ambience" / "a_b.ogg").write_bytes(b"OggS" + b"B" * 128)
    (kit_b / "sfx" / "st_b.ogg").write_bytes(b"OggS" + b"T" * 128)
    (kit_b / "library.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "environments": [
                    {
                        "id": "env_b",
                        "name": "Ambiente B",
                        "category": "station",
                        "variants": {"normal": "amb_b"},
                        "elements": [],
                    }
                ],
                "assets": [
                    {
                        "id": "amb_b",
                        "title": "Amb B",
                        "file": "ambience/a_b.ogg",
                        "type": "ambience",
                        "credit": {"author": "B", "source_url": "U", "license": "CC0"},
                    },
                    {
                        "id": "stinger_b",
                        "title": "Stinger B",
                        "file": "sfx/st_b.ogg",
                        "type": "stinger",
                        "credit": {"author": "B", "source_url": "U", "license": "CC0"},
                    },
                ],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    app_a = create_app(Settings(audio_dir=kit_a, db_path=db_path))
    try:
        client_a = TestClient(app_a)
        put_res = client_a.put(
            "/api/session-state",
            json={
                "mood_zone_id": "horror",
                "combat_mode": True,
                "environment_id": "env_a",
                "variant_key": "emergency",
                "intensity": 0.8,
                "active_element_ids": ["elem_a"],
                "active_layers": [
                    {"slot": 1, "asset_id": "layer_a", "volume": 0.6, "enabled": True}
                ],
                "stinger_asset_id": "stinger_a",
            },
        )
        assert put_res.status_code == 200
    finally:
        app_a.state.engine.dispose()
        close_log_handlers()

    app_b = create_app(Settings(audio_dir=kit_b, db_path=db_path))
    try:
        client_b = TestClient(app_b)
        state_res = client_b.get("/api/session-state")
        assert state_res.status_code == 200
        body = state_res.json()
        assert body["mood_zone_id"] == "silence"
        assert body["combat_mode"] is False
        assert body["environment_id"] == "env_b"
        assert body["variant_key"] == "normal"
        assert body["active_element_ids"] == []
        assert body["active_layers"] == []
        assert body["stinger_asset_id"] == "stinger_b"
        assert len(body["fallback_notes"]) >= 4
    finally:
        app_b.state.engine.dispose()
        close_log_handlers()


def test_blind_edit_preset_create_and_update_does_not_mutate_session_state(tmp_path: Path) -> None:
    """Garante que criar ou editar presets em silêncio preserva o /api/session-state ativo."""
    audio_dir = _build_m2_audio_dir(tmp_path / "audio")
    db_path = tmp_path / "blind_edit.db"
    app = create_app(Settings(audio_dir=audio_dir, db_path=db_path))

    try:
        client = TestClient(app)

        live_state = client.put(
            "/api/session-state",
            json={
                "mood_zone_id": "silence",
                "combat_mode": False,
                "environment_id": "cargo_ship",
                "variant_key": "normal",
                "intensity": 0.6,
                "active_element_ids": [],
                "active_layers": [],
                "stinger_asset_id": None,
            },
        )
        assert live_state.status_code == 200
        baseline = client.get("/api/session-state").json()
        assert baseline["fallback_notes"] == []

        created = client.post(
            "/api/presets",
            json={
                "name": "01. EMBOSCADA PREPARADA",
                "mood_zone_id": "horror",
                "combat_mode": True,
                "environment_id": "cargo_ship",
                "variant_key": "normal",
                "intensity": 0.95,
                "active_element_ids": [],
                "active_layers": [],
                "volumes": {"master": 0.9, "music": 0.85, "ambience": 0.7, "sfx": 0.95},
                "stinger_asset_id": None,
                "scene_objective": "Sobreviver ao choque",
                "scene_threat_clock": "3/4",
            },
        )
        assert created.status_code == 201
        preset_id = created.json()["id"]

        after_create = client.get("/api/session-state").json()
        assert after_create == baseline

        updated = client.put(
            f"/api/presets/{preset_id}",
            json={
                "name": "01. EMBOSCADA REVISADA",
                "mood_zone_id": "panic",
                "combat_mode": True,
                "intensity": 1.0,
                "scene_objective": "Fugir para cápsula",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "01. EMBOSCADA REVISADA"
        assert updated.json()["mood_zone_id"] == "panic"

        after_update = client.get("/api/session-state").json()
        assert after_update == baseline
    finally:
        app.state.engine.dispose()
        close_log_handlers()
