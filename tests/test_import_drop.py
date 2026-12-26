"""Testes unitários e de integração leve para `scripts/import_drop.py`."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import yaml

from app.services.catalog_service import CatalogService
from scripts.import_drop import (
    SOURCE_PRESETS,
    CreditOptions,
    DropImporter,
    IncrementalManifestMerger,
    PreparedDropAsset,
    build_credit_block,
    infer_environment_category,
    infer_sfx_category,
    trigger_library_reload,
)
from scripts.prepare_audio import DEFAULT_ZONES, ProcessedAsset


def _write_fake_ogg(path: Path, size: int = 1024) -> None:
    """Cria um arquivo `.ogg` sintético mínimo para testes de catálogo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"OggS" + b"\x00" * size)


def test_infer_sfx_and_environment_categories() -> None:
    """Valida inferência de categoria SFX e ambiente pelas subpastas EN/PT."""
    assert infer_sfx_category(Path("sfx/alert_combat/siren.wav"), "sfx") == "alert_combat"
    assert infer_sfx_category(Path("sfx/criatura/growl.wav"), "sfx") == "creature_horror"
    assert infer_sfx_category(Path("sfx/humano/breath.wav"), "sfx") == "human"
    assert infer_sfx_category(Path("sfx/ambiente/metal.wav"), "sfx") == "ambience"
    assert infer_sfx_category(Path("sfx/beep.wav"), "sfx") == "ship_mech"
    assert infer_sfx_category(Path("stingers/hit.wav"), "stinger") == "alert_combat"

    assert infer_environment_category(Path("ambience/station/medbay.wav")) == "station"
    assert infer_environment_category(Path("ambience/superficie/dust.wav")) == "surface"
    assert infer_environment_category(Path("ambience/custom/void.wav")) == "custom"
    assert infer_environment_category(Path("ambience/hull.wav")) == "ship"


def test_build_credit_block_presets_overrides_and_metadata() -> None:
    """Valida os 5 presets `--source`, overrides CLI e precedência do sidecar JSON."""
    expected_sources = {"tabletop-audio", "sonniss", "incompetech", "white-bat", "freesound"}
    assert set(SOURCE_PRESETS.keys()) == expected_sources

    for source_name, preset in SOURCE_PRESETS.items():
        credit = build_credit_block(CreditOptions(source=source_name))
        assert credit["author"] == preset.author
        assert credit["source_url"] == preset.source_url
        assert credit["license"] == preset.license
        assert credit["license_url"] == preset.license_url
        assert credit["modified"] is True
        assert "import_drop.py" in credit["modification_note"]

    # Override CLI sobrescreve preset genérico
    overridden = build_credit_block(
        CreditOptions(
            source="freesound",
            author="Autor Custom",
            license="CC0 1.0",
            source_url="https://example.com/sound",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        )
    )
    assert overridden["author"] == "Autor Custom"
    assert overridden["license"] == "CC0 1.0"
    assert overridden["source_url"] == "https://example.com/sound"
    assert overridden["license_url"] == "https://creativecommons.org/publicdomain/zero/1.0/"

    # Sidecar `sources_metadata.json` tem maior especificidade por arquivo
    from_meta = build_credit_block(
        CreditOptions(source="freesound", author="Autor CLI"),
        metadata_entry={
            "author": "Autor Sidecar",
            "source_url": "https://freesound.org/people/x/sounds/1",
            "license": "CC-BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
        },
    )
    assert from_meta["author"] == "Autor Sidecar"
    assert from_meta["source_url"] == "https://freesound.org/people/x/sounds/1"


def test_incremental_merge_preserves_existing_assets_and_environments_and_validates_catalog(
    tmp_path: Path,
) -> None:
    """Preserva 100% dos assets/ambientes existentes e gera catálogo válido no `CatalogService`."""
    output_dir = tmp_path / "processed"
    manifest_path = output_dir / "library.yaml"

    # Cria arquivos de áudio reais sintéticos para validação completa do CatalogService
    existing_files = [
        "ambience/cargo_normal.ogg",
        "variants/cargo_emergency.ogg",
        "elements/vent.ogg",
        "ambience/station_normal.ogg",
        "music/routine/calm.ogg",
    ]
    for rel in existing_files:
        _write_fake_ogg(output_dir / rel)

    base_manifest = {
        "schema_version": 1,
        "zones": DEFAULT_ZONES,
        "environments": [
            {
                "id": "cargo_freighter",
                "name": "Cargueiro Industrial",
                "category": "ship",
                "tags": ["nave", "casco"],
                "variants": {
                    "normal": "ambience_cargo_normal",
                    "emergency": "variant_cargo_emergency",
                },
                "elements": [
                    {
                        "id": "vent",
                        "name": "Ventilação",
                        "asset_id": "element_vent",
                        "default_gain": 0.65,
                    }
                ],
            },
            {
                "id": "orbital_station",
                "name": "Estação Orbital",
                "category": "station",
                "tags": ["estacao"],
                "variants": {"normal": "ambience_station_normal"},
                "elements": [],
            },
        ],
        "assets": [
            {
                "id": "ambience_cargo_normal",
                "title": "Cargueiro Normal",
                "file": "ambience/cargo_normal.ogg",
                "type": "ambience",
                "tags": ["nave"],
                "duration_sec": 60.0,
                "loudness_lufs": -16.0,
                "gain_db": -1.5,
                "credit": {
                    "author": "Autor Curado 1",
                    "source_url": "https://example.com/1",
                    "license": "CC0 1.0",
                },
            },
            {
                "id": "variant_cargo_emergency",
                "title": "Cargueiro Emergência",
                "file": "variants/cargo_emergency.ogg",
                "type": "variant",
                "tags": ["alerta"],
                "duration_sec": 45.0,
                "loudness_lufs": -16.0,
                "gain_db": 0.0,
                "credit": {
                    "author": "Autor Curado 2",
                    "source_url": "https://example.com/2",
                    "license": "CC0 1.0",
                },
            },
            {
                "id": "element_vent",
                "title": "Ventilação",
                "file": "elements/vent.ogg",
                "type": "element",
                "tags": [],
                "duration_sec": 20.0,
                "loudness_lufs": -16.0,
                "gain_db": 0.0,
                "credit": {
                    "author": "Autor Curado 3",
                    "source_url": "https://example.com/3",
                    "license": "CC0 1.0",
                },
            },
            {
                "id": "ambience_station_normal",
                "title": "Estação Normal",
                "file": "ambience/station_normal.ogg",
                "type": "ambience",
                "tags": [],
                "duration_sec": 55.0,
                "loudness_lufs": -16.0,
                "gain_db": 0.0,
                "credit": {
                    "author": "Autor Curado 4",
                    "source_url": "https://example.com/4",
                    "license": "CC0 1.0",
                },
            },
            {
                "id": "music_calm",
                "title": "Calma Orbital",
                "file": "music/routine/calm.ogg",
                "type": "music",
                "zone_id": "routine",
                "tags": ["calmo"],
                "duration_sec": 120.0,
                "loudness_lufs": -16.0,
                "gain_db": 0.5,
                "credit": {
                    "author": "Autor Curado 5",
                    "source_url": "https://example.com/5",
                    "license": "CC-BY 4.0",
                },
            },
        ],
    }
    manifest_path.write_text(
        yaml.safe_dump(base_manifest, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    new_assets = [
        PreparedDropAsset(
            processed=ProcessedAsset(
                asset_id="music_combat_assault",
                title="Combat Assault",
                asset_type="music",
                relative_file="music/combat/combat_assault.ogg",
                source_relative_file="music/combat/combat_assault.mp3",
                duration_sec=142.0,
                loudness_lufs=-16.0,
                zone_id="combat",
            )
        ),
        PreparedDropAsset(
            processed=ProcessedAsset(
                asset_id="ambience_derelict_hall",
                title="Derelict Hall",
                asset_type="ambience",
                relative_file="ambience/station/derelict_hall.ogg",
                source_relative_file="ambience/station/derelict_hall.mp3",
                duration_sec=89.5,
                loudness_lufs=-16.0,
            ),
            env_category="station",
        ),
        PreparedDropAsset(
            processed=ProcessedAsset(
                asset_id="layer_sub_drone",
                title="Sub Drone",
                asset_type="layer",
                relative_file="layers/sub_drone.ogg",
                source_relative_file="layers/sub_drone.wav",
                duration_sec=72.0,
                loudness_lufs=-16.0,
            )
        ),
        PreparedDropAsset(
            processed=ProcessedAsset(
                asset_id="sfx_klaxon",
                title="Klaxon",
                asset_type="sfx",
                relative_file="sfx/alert_combat/klaxon.ogg",
                source_relative_file="sfx/alert_combat/klaxon.wav",
                duration_sec=1.8,
                loudness_lufs=-14.0,
            ),
            sfx_category="alert_combat",
        ),
        PreparedDropAsset(
            processed=ProcessedAsset(
                asset_id="stinger_shock",
                title="Shock",
                asset_type="stinger",
                relative_file="stingers/shock.ogg",
                source_relative_file="stingers/shock.wav",
                duration_sec=2.2,
                loudness_lufs=-14.0,
            ),
            sfx_category="alert_combat",
        ),
    ]
    for item in new_assets:
        _write_fake_ogg(output_dir / item.processed.relative_file)

    merger = IncrementalManifestMerger(
        manifest_path=manifest_path,
        credit_options=CreditOptions(source="sonniss"),
    )
    summary = merger.merge(new_assets)

    assert len(summary.added_ids) == 5
    assert summary.added_environment_ids == ["derelict_hall"]
    assert summary.skipped_files == []

    merged = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    # Ambientes e assets originais preservados integralmente na ordem original
    assert merged["environments"][:2] == base_manifest["environments"]
    assert merged["assets"][:5] == base_manifest["assets"]
    assert len(merged["assets"]) == 10
    assert len(merged["environments"]) == 3
    assert merged["environments"][2]["category"] == "station"
    assert merged["environments"][2]["variants"] == {"normal": "ambience_derelict_hall"}

    added_by_id = {entry["id"]: entry for entry in merged["assets"][5:]}
    assert added_by_id["music_combat_assault"]["zone_id"] == "combat"
    assert added_by_id["sfx_klaxon"]["category"] == "alert_combat"
    assert added_by_id["sfx_klaxon"]["duck_music"] is False
    assert added_by_id["stinger_shock"]["duck_music"] is True
    assert added_by_id["layer_sub_drone"]["credit"]["author"] == SOURCE_PRESETS["sonniss"].author

    # Validação real pelo CatalogService
    catalog = CatalogService(output_dir)
    report = catalog.get_validation_report()
    assert report.errors == []
    assert report.total_assets == 10
    assert report.available_count == 10


def test_incremental_merge_skips_existing_files_and_deduplicates_colliding_ids(
    tmp_path: Path,
) -> None:
    """Ignora arquivos já presentes e cria sufixo `_2` quando um novo arquivo colide em ID."""
    manifest_path = tmp_path / "library.yaml"
    manifest_path.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "zones": DEFAULT_ZONES,
                "environments": [],
                "assets": [
                    {
                        "id": "sfx_alarm",
                        "title": "Alarme Original",
                        "file": "sfx/ship_mech/alarm.ogg",
                        "type": "sfx",
                        "category": "ship_mech",
                        "gain_db": -2.0,
                        "credit": {
                            "author": "Original",
                            "source_url": "https://example.com/orig",
                            "license": "CC0",
                        },
                    }
                ],
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    merger = IncrementalManifestMerger(
        manifest_path=manifest_path,
        credit_options=CreditOptions(source="white-bat"),
    )
    summary = merger.merge(
        [
            PreparedDropAsset(
                processed=ProcessedAsset(
                    asset_id="sfx_alarm",
                    title="Alarm Duplicate File",
                    asset_type="sfx",
                    relative_file="sfx/ship_mech/alarm.ogg",
                    source_relative_file="sfx/ship_mech/alarm.wav",
                    duration_sec=1.5,
                    loudness_lufs=-14.0,
                ),
                sfx_category="ship_mech",
            ),
            PreparedDropAsset(
                processed=ProcessedAsset(
                    asset_id="sfx_alarm",
                    title="Alarm Combat Variant",
                    asset_type="sfx",
                    relative_file="sfx/alert_combat/alarm.ogg",
                    source_relative_file="sfx/alert_combat/alarm.wav",
                    duration_sec=2.1,
                    loudness_lufs=-14.0,
                ),
                sfx_category="alert_combat",
            ),
        ]
    )

    assert summary.skipped_files == ["sfx/ship_mech/alarm.ogg"]
    assert summary.added_ids == ["sfx_alarm_2"]

    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    assert len(data["assets"]) == 2
    assert data["assets"][0]["title"] == "Alarme Original"
    assert data["assets"][0]["gain_db"] == -2.0
    assert data["assets"][1]["id"] == "sfx_alarm_2"
    assert data["assets"][1]["category"] == "alert_combat"


def test_drop_importer_prunes_long_loops_and_keeps_music_unpruned(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Poda loops > 90 s, mantém música intacta e aplica trim+apad em SFX curtos."""
    inbox = tmp_path / "inbox"
    output = tmp_path / "processed"
    (inbox / "ambience").mkdir(parents=True)
    (inbox / "music" / "combat").mkdir(parents=True)
    (inbox / "sfx" / "alert_combat").mkdir(parents=True)

    (inbox / "ambience" / "long_hum.wav").write_bytes(b"fake-amb")
    (inbox / "music" / "combat" / "long_theme.mp3").write_bytes(b"fake-music")
    (inbox / "sfx" / "alert_combat" / "ping.wav").write_bytes(b"fake-sfx")

    recorded_cmds: list[list[str]] = []
    current_source = ""
    stats_json = json.dumps(
        {
            "input_i": "-15.50",
            "input_tp": "-2.30",
            "input_lra": "4.20",
            "input_thresh": "-26.00",
            "target_offset": "0.50",
        }
    )

    def fake_run(cmd: list[str], **kwargs) -> SimpleNamespace:
        nonlocal current_source
        recorded_cmds.append(cmd)
        if cmd[0] == "ffprobe":
            target = cmd[-1]
            if "long_hum" in target or "long_theme" in target:
                return SimpleNamespace(returncode=0, stdout="180.00\n", stderr="")
            if "pruned_" in target:
                return SimpleNamespace(returncode=0, stdout="90.00\n", stderr="")
            if "ping" in target or current_source == "ping":
                return SimpleNamespace(returncode=0, stdout="1.20\n", stderr="")
            return SimpleNamespace(returncode=0, stdout="90.00\n", stderr="")
        if "-f" in cmd and "null" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr=stats_json)
        if "ping.wav" in " ".join(cmd):
            current_source = "ping"
        elif "long_hum.wav" in " ".join(cmd):
            current_source = "long_hum"
        elif "long_theme.mp3" in " ".join(cmd):
            current_source = "long_theme"
        out_path = Path(cmd[-1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"OggS" + b"\x00" * 2048)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("scripts.prepare_audio.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("scripts.prepare_audio.subprocess.run", fake_run)
    monkeypatch.setattr("scripts.import_drop.subprocess.run", fake_run)

    importer = DropImporter(
        inbox_dir=inbox,
        output_dir=output,
        credit_options=CreditOptions(source="tabletop-audio"),
        loop_crossfade=2.0,
        max_loop_duration=90.0,
    )
    summary = importer.run(dry_run=False)

    assert len(summary.added_ids) == 3
    cmd_strings = [" ".join(cmd) for cmd in recorded_cmds if cmd[0] == "ffmpeg"]

    # Ambiente longo recebeu poda explícita -t 90.0 + -vn e loop crossfade 2.0 s
    assert any("long_hum.wav" in s and "-vn" in s and "-t 90.0" in s for s in cmd_strings)
    assert any("acrossfade=d=2.0" in s for s in cmd_strings)
    # Música longa NÃO foi podada
    assert not any("long_theme.mp3" in s and "-t 90.0" in s for s in cmd_strings)
    # SFX curto recebeu silenceremove + apad=pad_dur=3
    assert any("ping.wav" in s and "areverse" in s for s in cmd_strings)
    assert any("apad=pad_dur=3" in s for s in cmd_strings)


def test_drop_importer_dry_run_has_zero_side_effects(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Garante que `--dry-run` não chama FFmpeg nem cria/altera `library.yaml`."""
    inbox = tmp_path / "inbox"
    output = tmp_path / "processed"
    (inbox / "sfx").mkdir(parents=True)
    (inbox / "sfx" / "door.wav").write_bytes(b"fake")

    called = False

    def fail_if_called(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("FFmpeg/subprocess não deve ser chamado em dry-run.")

    monkeypatch.setattr("scripts.prepare_audio.subprocess.run", fail_if_called)
    monkeypatch.setattr("scripts.import_drop.subprocess.run", fail_if_called)

    importer = DropImporter(
        inbox_dir=inbox,
        output_dir=output,
        credit_options=CreditOptions(source="incompetech"),
    )
    summary = importer.run(dry_run=True)

    assert summary.dry_run is True
    assert summary.added_ids == ["sfx_door"]
    assert not called
    assert not (output / "library.yaml").exists()


def test_trigger_library_reload_success_and_offline_fallback(monkeypatch) -> None:
    """Trata resposta HTTP 200 e servidor offline sem lançar exceções."""

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def getcode(self) -> int:
            return 200

    monkeypatch.setattr(
        "scripts.import_drop.urllib.request.urlopen",
        lambda req, timeout=5.0: FakeResponse(),
    )
    ok_res = trigger_library_reload("http://127.0.0.1:8420")
    assert ok_res.ok is True
    assert ok_res.status_code == 200

    def raise_offline(req, timeout=5.0):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("scripts.import_drop.urllib.request.urlopen", raise_offline)
    offline_res = trigger_library_reload("http://127.0.0.1:8420")
    assert offline_res.ok is False
    assert offline_res.status_code is None
    assert "indisponível" in offline_res.message
