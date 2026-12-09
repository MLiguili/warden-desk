"""Testes unitários para as melhorias P0/P1 em `scripts/prepare_audio.py`."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import yaml

from scripts.prepare_audio import (
    AudioNormalizer,
    ManifestDraftBuilder,
    ProcessedAsset,
    clean_title,
    infer_zone_id,
    target_for_type,
)


def test_target_for_type_uses_safe_true_peak() -> None:
    """Garante teto de True Peak em -2.0 dBTP para evitar overshoot em libopus."""
    sfx_target = target_for_type("sfx", -16.0, -14.0)
    music_target = target_for_type("music", -16.0, -14.0)

    assert sfx_target.integrated_lufs == -14.0
    assert sfx_target.true_peak_db == -2.0
    assert music_target.integrated_lufs == -16.0
    assert music_target.true_peak_db == -2.0


def test_infer_zone_id_and_clean_title() -> None:
    """Valida inferência de zona por subpasta e limpeza de prefixos/extensões."""
    assert infer_zone_id(Path("music/horror/01_void_wav.mp3")) == "horror"
    assert infer_zone_id(Path("music/Mistério/tema.wav")) == "mystery"
    assert infer_zone_id(Path("music/combate/boss.wav")) == "combat"
    assert infer_zone_id(Path("music/01_drone.mp3")) == "paranoia"

    assert clean_title("01_drone_space_wind_scifi_wav") == "Drone Space Wind Scifi"
    assert clean_title("02-door-slam_mp3") == "Door Slam"


def test_process_short_sfx_uses_vn_trim_and_apad(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Verifica que SFX < 3 s usa `-vn`, `--trim-silence` padrão e `apad=pad_dur=3`."""
    commands: list[list[str]] = []
    stats_json = json.dumps(
        {
            "input_i": "-15.20",
            "input_tp": "-2.50",
            "input_lra": "3.10",
            "input_thresh": "-26.00",
            "target_offset": "1.20",
        }
    )

    def fake_run(cmd: list[str], **kwargs) -> SimpleNamespace:
        commands.append(cmd)
        if cmd[0] == "ffprobe":
            return SimpleNamespace(returncode=0, stdout="1.40\n", stderr="")
        if "-f" in cmd and "null" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr=stats_json)
        out_path = Path(cmd[-1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"OggS" + b"\x00" * 1024)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("scripts.prepare_audio.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("scripts.prepare_audio.subprocess.run", fake_run)

    src = tmp_path / "raw" / "sfx" / "02_door_slam_wav.mp3"
    src.parent.mkdir(parents=True)
    src.write_bytes(b"fake-mp3")

    normalizer = AudioNormalizer()
    result = normalizer.process_file(
        source=src,
        output_root=tmp_path / "processed",
        relative_source=Path("sfx/02_door_slam_wav.mp3"),
        asset_type="sfx",
    )

    assert result.asset_id == "sfx_02_door_slam_wav"
    assert result.title == "Door Slam"
    assert result.loudness_lufs == -15.20

    ffmpeg_cmds = [cmd for cmd in commands if cmd[0] == "ffmpeg"]
    assert len(ffmpeg_cmds) == 4
    for cmd in ffmpeg_cmds:
        assert "-vn" in cmd

    # Passo 0: WAV temporário com dupla inversão silenceremove
    assert "areverse" in " ".join(ffmpeg_cmds[0])
    # Passo 1: medição com apad para SFX < 3 s
    assert "apad=pad_dur=3" in " ".join(ffmpeg_cmds[1])


def test_loop_crossfade_uses_two_inputs_and_asetpts(
    tmp_path: Path,
    monkeypatch,
) -> None:
    """Garante que `--loop-crossfade` usa WAV intermediário e 2 inputs com `asetpts`."""
    commands: list[list[str]] = []
    stats_json = json.dumps(
        {
            "input_i": "-16.05",
            "input_tp": "-3.10",
            "input_lra": "4.00",
            "input_thresh": "-27.00",
            "target_offset": "0.05",
        }
    )

    def fake_run(cmd: list[str], **kwargs) -> SimpleNamespace:
        commands.append(cmd)
        if cmd[0] == "ffprobe":
            return SimpleNamespace(returncode=0, stdout="20.00\n", stderr="")
        if "-f" in cmd and "null" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr=stats_json)
        out_path = Path(cmd[-1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"OggS" + b"\x00" * 2048)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("scripts.prepare_audio.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("scripts.prepare_audio.subprocess.run", fake_run)

    src = tmp_path / "raw" / "ambience" / "01_machine_hum.mp3"
    src.parent.mkdir(parents=True)
    src.write_bytes(b"fake-mp3")

    normalizer = AudioNormalizer(loop_crossfade=2.0)
    normalizer.process_file(
        source=src,
        output_root=tmp_path / "processed",
        relative_source=Path("ambience/01_machine_hum.mp3"),
        asset_type="ambience",
    )

    crossfade_cmds = [cmd for cmd in commands if cmd[0] == "ffmpeg" and "-filter_complex" in cmd]
    assert len(crossfade_cmds) == 1
    cmd_str = " ".join(crossfade_cmds[0])
    assert cmd_str.count(" -i ") == 2
    assert "asetpts=PTS-STARTPTS" in cmd_str
    assert "acrossfade=d=2.0" in cmd_str


def test_manifest_draft_builder_imports_tasl_and_builds_environments(tmp_path: Path) -> None:
    """Valida geração TASL CC-BY 4.0 a partir de `sources_metadata.json` + ambientes padrão."""
    metadata_file = tmp_path / "sources_metadata.json"
    metadata_file.write_text(
        json.dumps(
            [
                {
                    "local_file": "music/horror/01_drone.mp3",
                    "title": "01_drone.wav",
                    "author": "ztitchez",
                    "source_url": "https://freesound.org/people/ztitchez/sounds/370754",
                    "license": "CC-BY 4.0",
                    "license_url": "https://creativecommons.org/licenses/by/4.0/",
                }
            ]
        ),
        encoding="utf-8",
    )

    assets = [
        ProcessedAsset(
            asset_id="music_01_drone",
            title="Drone",
            asset_type="music",
            relative_file="music/horror/01_drone.ogg",
            source_relative_file="music/horror/01_drone.mp3",
            duration_sec=76.3,
            loudness_lufs=-16.0,
            zone_id="horror",
        ),
        ProcessedAsset(
            asset_id="ambience_01_hull",
            title="Hull Hum",
            asset_type="ambience",
            relative_file="ambience/01_hull.ogg",
            source_relative_file="ambience/01_hull.mp3",
            duration_sec=60.0,
            loudness_lufs=-16.0,
        ),
        ProcessedAsset(
            asset_id="element_01_radio",
            title="Radio Static",
            asset_type="element",
            relative_file="elements/01_radio.ogg",
            source_relative_file="elements/01_radio.mp3",
            duration_sec=20.0,
            loudness_lufs=-16.0,
        ),
    ]

    manifest_path = tmp_path / "library.yaml"
    builder = ManifestDraftBuilder(manifest_path, sources_metadata_path=metadata_file)
    builder.write_or_merge(assets)

    loaded = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    music_entry = loaded["assets"][0]
    assert music_entry["zone_id"] == "horror"
    assert music_entry["gain_db"] == 0.0
    assert music_entry["credit"]["author"] == "ztitchez"
    assert music_entry["credit"]["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
    assert music_entry["credit"]["modified"] is True
    assert "prepare_audio.py" in music_entry["credit"]["modification_note"]

    assert len(loaded["environments"]) == 1
    assert loaded["environments"][0]["variants"]["normal"] == "ambience_01_hull"
    assert loaded["environments"][0]["elements"][0]["asset_id"] == "element_01_radio"
