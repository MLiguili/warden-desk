"""Testes do catálogo declarativo (`library.yaml`), validação E4 e streaming seguro."""

from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _build_sample_audio_dir(base_dir: Path) -> Path:
    """Cria uma pasta de áudio temporária com `library.yaml` e arquivos simulados."""
    (base_dir / "music").mkdir(parents=True)
    (base_dir / "ambience").mkdir(parents=True)
    (base_dir / "elements").mkdir(parents=True)
    (base_dir / "sfx").mkdir(parents=True)

    (base_dir / "music" / "mystery_01.ogg").write_bytes(b"OggS" + b"M" * 2048)
    (base_dir / "ambience" / "hull_hum.ogg").write_bytes(b"OggS" + b"A" * 1024)
    (base_dir / "elements" / "radio.mp3").write_bytes(b"ID3" + b"E" * 512)
    (base_dir / "sfx" / "airlock.ogg").write_bytes(b"OggS" + b"S" * 512)
    (base_dir / "sfx" / "empty.ogg").write_bytes(b"")
    (base_dir / "sfx" / "orphan_sound.ogg").write_bytes(b"OggS" + b"O" * 128)

    manifest = {
        "schema_version": 1,
        "environments": [],
        "assets": [
            {
                "id": "music_mystery_01",
                "title": "Cold Telemetry",
                "file": "music/mystery_01.ogg",
                "type": "music",
                "zone_id": "mystery",
                "gain_db": -1.5,
                "credit": {
                    "author": "ztitchez",
                    "source_url": "https://freesound.org/s/370754",
                    "license": "CC-BY 4.0",
                    "license_url": "https://creativecommons.org/licenses/by/4.0/",
                    "modified": True,
                    "modification_note": "Normalizado para -16 LUFS",
                },
            },
            {
                "id": "ambience_hull_hum",
                "title": "Hull Hum",
                "file": "ambience/hull_hum.ogg",
                "type": "ambience",
                "credit": {
                    "author": "duckduckpony",
                    "source_url": "https://freesound.org/s/130518",
                    "license": "CC-BY 4.0",
                },
            },
            {
                "id": "element_radio",
                "title": "Radio Static",
                "file": "elements/radio.mp3",
                "type": "element",
                "credit": {
                    "author": "TODO: preencher autor",
                    "source_url": "",
                    "license": "CC0",
                },
            },
            {
                "id": "sfx_airlock",
                "title": "Airlock Seal",
                "file": "sfx/airlock.ogg",
                "type": "sfx",
                "category": "ship_mech",
                "credit": {
                    "author": "bennstir",
                    "source_url": "https://freesound.org/s/80929",
                    "license": "CC0",
                },
            },
            {
                "id": "sfx_missing",
                "title": "Missing Sound",
                "file": "sfx/nao_existe.ogg",
                "type": "sfx",
                "category": "alert_combat",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
            {
                "id": "sfx_empty",
                "title": "Empty Sound",
                "file": "sfx/empty.ogg",
                "type": "sfx",
                "category": "alert_combat",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
            {
                "id": "evil_traversal",
                "title": "Traversal",
                "file": "../segredo.ogg",
                "type": "sfx",
                "category": "alert_combat",
                "credit": {"author": "A", "source_url": "U", "license": "CC0"},
            },
        ],
    }
    (base_dir / "library.yaml").write_text(
        yaml.safe_dump(manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return base_dir


def test_library_endpoints_validation_credits_and_reload(tmp_path: Path) -> None:
    """Valida catálogo, fallback de ambientes, TASL, diagnósticos E4 e reload."""
    audio_dir = _build_sample_audio_dir(tmp_path / "audio")
    settings = Settings(audio_dir=audio_dir, db_path=tmp_path / "warden.db")
    app = create_app(settings)
    try:
        client = TestClient(app)

        lib_res = client.get("/api/library")
        assert lib_res.status_code == 200
        lib = lib_res.json()
        assert len(lib["zones"]) == 10
        mystery = next(z for z in lib["zones"] if z["id"] == "mystery")
        assert mystery["track_count"] == 1
        assert len(lib["environments"]) == 1
        assert lib["environments"][0]["variants"]["normal"] == "ambience_hull_hum"
        assert lib["environments"][0]["elements"][0]["asset_id"] == "element_radio"

        music_asset = next(a for a in lib["assets"] if a["id"] == "music_mystery_01")
        assert music_asset["gain_db"] == -1.5
        assert music_asset["credit"]["modified"] is True
        assert (
            music_asset["credit"]["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
        )

        val_res = client.get("/api/library/validation")
        assert val_res.status_code == 200
        val = val_res.json()
        err_codes = {item["code"] for item in val["errors"]}
        warn_codes = {item["code"] for item in val["warnings"]}
        assert {"MISSING_FILE", "EMPTY_FILE", "PATH_TRAVERSAL"} <= err_codes
        assert {"MP3_LOOP_RISK", "MISSING_CREDIT", "ORPHAN_FILE"} <= warn_codes
        assert "sfx/orphan_sound.ogg" in val["orphan_files"]

        credits_res = client.get("/api/library/credits")
        assert credits_res.status_code == 200
        assert "ztitchez" in credits_res.json()["markdown"]

        reload_res = client.post("/api/library/reload")
        assert reload_res.status_code == 200
        assert reload_res.json()["total_assets"] == 7
    finally:
        app.state.engine.dispose()


def test_media_streaming_range_and_path_traversal_protection(tmp_path: Path) -> None:
    """Valida streaming 200/206 e bloqueios 400/403/404 na rota `/api/media`."""
    audio_dir = _build_sample_audio_dir(tmp_path / "audio")
    settings = Settings(audio_dir=audio_dir, db_path=tmp_path / "warden.db")
    app = create_app(settings)
    try:
        client = TestClient(app)

        ok_res = client.get("/api/media/music_mystery_01")
        assert ok_res.status_code == 200
        assert ok_res.headers["accept-ranges"] == "bytes"
        assert len(ok_res.content) == 2052

        range_res = client.get(
            "/api/media/music_mystery_01",
            headers={"Range": "bytes=0-15"},
        )
        assert range_res.status_code == 206
        assert range_res.headers["content-range"].startswith("bytes 0-15/")
        assert len(range_res.content) == 16

        missing_res = client.get("/api/media/sfx_missing")
        assert missing_res.status_code == 404
        assert missing_res.json()["detail"]["code"] == "ASSET_NOT_FOUND"

        unknown_res = client.get("/api/media/nao_registrado")
        assert unknown_res.status_code == 404

        traversal_yaml = client.get("/api/media/evil_traversal")
        assert traversal_yaml.status_code == 403
        assert traversal_yaml.json()["detail"]["code"] == "PATH_TRAVERSAL_BLOCKED"

        invalid_id = client.get("/api/media/sfx/airlock")
        assert invalid_id.status_code == 400
        assert invalid_id.json()["detail"]["code"] == "INVALID_ASSET_ID"
    finally:
        app.state.engine.dispose()


def test_degraded_mode_when_audio_dir_missing(tmp_path: Path) -> None:
    """Garante inicialização sem crash quando `WARDEN_AUDIO_DIR` não existe."""
    settings = Settings(
        audio_dir=tmp_path / "inexistente",
        db_path=tmp_path / "warden.db",
    )
    app = create_app(settings)
    try:
        client = TestClient(app)
        res = client.get("/api/library")
        assert res.status_code == 200
        body = res.json()
        assert len(body["zones"]) == 10
        assert body["assets"] == []
        assert body["validation"]["manifest_found"] is False
    finally:
        app.state.engine.dispose()
