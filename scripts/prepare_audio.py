"""Utilitário CLI de normalização de loudness e curadoria do kit de áudio (A7 / NF9).

Funcionalidades principais:
1. Normaliza loudness via FFmpeg `loudnorm` em 2 passes (True Peak -2.0 dBTP):
   - Música, Ambientes, Variantes, Elementos e Camadas -> -16 LUFS
   - SFX e Stingers -> -14 LUFS (com `apad=pad_dur=3` para clipes < 3 s)
2. Aparo automático de silêncio nas pontas (`--trim-silence`) habilitado por padrão
   para SFX e Stingers, eliminando atraso inicial acima de 50 ms (NF1).
3. Opção `--loop-crossfade <seg>` para loops contínuos usando WAV intermediário +
   2 inputs separados com `asetpts=PTS-STARTPTS`.
4. Converte para OGG Opus (`libopus`, 48 kHz) com `-vn` para eliminar streams de
   capa e encoder padding de MP3 (B6).
5. Gera/atualiza `library.yaml` com créditos TASL CC-BY 4.0 a partir de
   `sources_metadata.json`, `gain_db: 0.0`, `zone_id` por subpasta e medição real
   de LUFS pós-encode.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".ogg", ".opus", ".flac", ".m4a", ".aac"}
LOOP_TYPES = {"ambience", "variant", "element", "layer"}
SHORT_SFX_TYPES = {"sfx", "stinger"}
MODIFICATION_NOTE = (
    "Normalizado (EBU R128) e transcodificado para OGG Opus 48 kHz via prepare_audio.py"
)

FOLDER_TYPE_MAP: dict[str, str] = {
    "music": "music",
    "musica": "music",
    "ambience": "ambience",
    "ambiente": "ambience",
    "ambientes": "ambience",
    "variant": "variant",
    "variants": "variant",
    "variantes": "variant",
    "element": "element",
    "elements": "element",
    "elementos": "element",
    "layer": "layer",
    "layers": "layer",
    "camadas": "layer",
    "sfx": "sfx",
    "stinger": "stinger",
    "stingers": "stinger",
}

ZONE_FOLDER_MAP: dict[str, str] = {
    "routine": "routine",
    "rotina": "routine",
    "mystery": "mystery",
    "misterio": "mystery",
    "hunt": "hunt",
    "cacada": "hunt",
    "panic": "panic",
    "panico": "panic",
    "horror": "horror",
    "tragedy": "tragedy",
    "tragedia": "tragedy",
    "isolation": "isolation",
    "isolamento": "isolation",
    "paranoia": "paranoia",
    "silence": "silence",
    "silencio": "silence",
    "combat": "combat",
    "combate": "combat",
}

DEFAULT_ZONES: list[dict[str, Any]] = [
    {"id": "routine", "name": "Rotina", "position": "ring", "order": 0, "accent_token": "routine"},
    {
        "id": "mystery",
        "name": "Mistério",
        "position": "ring",
        "order": 1,
        "accent_token": "mystery",
    },
    {
        "id": "hunt",
        "name": "Caçada / Tenso",
        "position": "ring",
        "order": 2,
        "accent_token": "hunt",
    },
    {
        "id": "panic",
        "name": "Pânico / Crise",
        "position": "ring",
        "order": 3,
        "accent_token": "panic",
    },
    {
        "id": "horror",
        "name": "Horror / Arrepiante",
        "position": "ring",
        "order": 4,
        "accent_token": "horror",
    },
    {
        "id": "tragedy",
        "name": "Tragédia / Perda",
        "position": "ring",
        "order": 5,
        "accent_token": "tragedy",
    },
    {
        "id": "isolation",
        "name": "Isolamento",
        "position": "ring",
        "order": 6,
        "accent_token": "isolation",
    },
    {
        "id": "paranoia",
        "name": "Paranoia",
        "position": "ring",
        "order": 7,
        "accent_token": "paranoia",
    },
    {
        "id": "silence",
        "name": "Silêncio / Neutro",
        "position": "center",
        "order": -1,
        "accent_token": "silence",
    },
    {
        "id": "combat",
        "name": "Combate",
        "position": "combat",
        "order": 99,
        "accent_token": "combat",
    },
]


@dataclass(frozen=True)
class LoudnessTarget:
    """Parâmetros alvo de loudness (EBU R128) e bitrate por categoria."""

    integrated_lufs: float
    true_peak_db: float
    lra: float
    bitrate: str


@dataclass(frozen=True)
class ProcessedAsset:
    """Resultado do processamento de um arquivo de áudio individual."""

    asset_id: str
    title: str
    asset_type: str
    relative_file: str
    source_relative_file: str
    duration_sec: float | None
    loudness_lufs: float
    zone_id: str | None = None


def slugify_id(text: str) -> str:
    """Converte um texto em um slug seguro (`^[a-z0-9][a-z0-9_-]*$`)."""
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", normalized.lower()).strip("_")
    if not slug or not slug[0].isalnum():
        return f"asset_{slug}" if slug else "asset_audio"
    return slug


def clean_title(stem: str) -> str:
    """Remove prefixos numéricos e sufixos de extensão residual para gerar título legível."""
    cleaned = re.sub(r"^\d+[_-]+", "", stem.strip())
    cleaned = re.sub(r"[_-]+(wav|mp3|ogg|opus|flac|m4a|aac)$", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace("_", " ").replace("-", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned.title() if cleaned else stem.title()


def infer_asset_type(relative_path: Path, fallback_type: str) -> str:
    """Infere o tipo do asset com base nos nomes das subpastas do caminho relativo."""
    for part in relative_path.parts[:-1]:
        mapped = FOLDER_TYPE_MAP.get(part.lower())
        if mapped:
            return mapped
    return fallback_type


def infer_zone_id(relative_path: Path, fallback_zone: str = "paranoia") -> str:
    """Infere a zona de mood pela subpasta de `music/<zona>/` aceitando slugs EN e PT."""
    for part in relative_path.parts[:-1]:
        normalized = (
            unicodedata.normalize("NFKD", part).encode("ascii", "ignore").decode("ascii").lower()
        )
        mapped = ZONE_FOLDER_MAP.get(normalized)
        if mapped:
            return mapped
    return fallback_zone


def target_for_type(asset_type: str, music_lufs: float, sfx_lufs: float) -> LoudnessTarget:
    """Retorna o alvo de loudness e bitrate apropriado para o tipo de asset."""
    if asset_type in SHORT_SFX_TYPES:
        return LoudnessTarget(
            integrated_lufs=sfx_lufs,
            true_peak_db=-2.0,
            lra=7.0,
            bitrate="96k",
        )
    return LoudnessTarget(
        integrated_lufs=music_lufs,
        true_peak_db=-2.0,
        lra=11.0,
        bitrate="128k",
    )


def _parse_float(value: Any) -> float | None:
    """Converte valores numéricos do JSON do loudnorm tratando `-inf`/`nan` com segurança."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


class AudioNormalizer:
    """Encapsula trim, normalização em 2 passes, loop crossfade e leitura de métricas."""

    def __init__(
        self,
        music_lufs: float = -16.0,
        sfx_lufs: float = -14.0,
        trim_silence: bool | None = None,
        loop_crossfade: float = 0.0,
    ) -> None:
        """Inicializa o normalizador verificando a disponibilidade de FFmpeg no PATH."""
        self.music_lufs = music_lufs
        self.sfx_lufs = sfx_lufs
        self.trim_silence = trim_silence
        self.loop_crossfade = max(0.0, loop_crossfade)
        self._ensure_ffmpeg()

    @staticmethod
    def _ensure_ffmpeg() -> None:
        """Garante que `ffmpeg` está acessível no PATH."""
        if not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg não encontrado no PATH. Instale o FFmpeg para continuar.")

    def _should_trim_silence(self, asset_type: str) -> bool:
        """Determina se o arquivo deve receber aparo de silêncio inicial/final."""
        if self.trim_silence is not None:
            return self.trim_silence
        return asset_type in SHORT_SFX_TYPES

    @staticmethod
    def _probe_duration(audio_path: Path) -> float | None:
        """Obtém a duração em segundos usando `ffprobe`, se disponível."""
        if not shutil.which("ffprobe"):
            return None
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ]
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
        try:
            return round(float(result.stdout.strip()), 2)
        except ValueError:
            return None

    def _prepare_working_wav(self, source: Path, wav_path: Path, trim_silence: bool) -> None:
        """Decodifica a fonte para WAV PCM 48 kHz estéreo, aplicando trim seguro se solicitado."""
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(source),
            "-vn",
        ]
        if trim_silence:
            trim_filter = (
                "silenceremove=start_periods=1:start_threshold=-55dB,"
                "areverse,"
                "silenceremove=start_periods=1:start_threshold=-55dB,"
                "areverse"
            )
            cmd.extend(["-af", trim_filter])
        cmd.extend(["-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(wav_path)])
        subprocess.run(cmd, check=True, capture_output=True, text=True)

    def _measure_loudness(
        self,
        source: Path,
        target: LoudnessTarget,
        pad_short_sfx: bool = False,
    ) -> dict[str, str]:
        """Executa o Passe 1 do filtro `loudnorm` e extrai o JSON de medição."""
        loudnorm_expr = (
            f"loudnorm=I={target.integrated_lufs}:TP={target.true_peak_db}"
            f":LRA={target.lra}:print_format=json"
        )
        filter_str = f"apad=pad_dur=3,{loudnorm_expr}" if pad_short_sfx else loudnorm_expr
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(source),
            "-vn",
            "-af",
            filter_str,
            "-f",
            "null",
            "-",
        ]
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", result.stderr, re.DOTALL)
        if not match:
            raise RuntimeError(f"Não foi possível extrair métricas loudnorm de {source.name}")
        return json.loads(match.group(0))

    @staticmethod
    def _build_loudnorm_pass2_filter(target: LoudnessTarget, stats: dict[str, str]) -> str:
        """Monta o filtro do Passe 2 com fallback dinâmico caso métricas não sejam finitas."""
        measured_i = _parse_float(stats.get("input_i"))
        measured_tp = _parse_float(stats.get("input_tp"))
        measured_lra = _parse_float(stats.get("input_lra"))
        measured_thresh = _parse_float(stats.get("input_thresh"))
        offset = _parse_float(stats.get("target_offset"))

        if None in (measured_i, measured_tp, measured_lra, measured_thresh, offset):
            return f"loudnorm=I={target.integrated_lufs}:TP={target.true_peak_db}:LRA={target.lra}"

        return (
            f"loudnorm=I={target.integrated_lufs}:TP={target.true_peak_db}:LRA={target.lra}"
            f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
            f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
            f":offset={stats['target_offset']}:linear=true"
        )

    def _encode_opus_from_source(
        self,
        source: Path,
        dest_path: Path,
        target: LoudnessTarget,
        audio_filter: str | None = None,
    ) -> None:
        """Codifica um stream de áudio para OGG Opus 48 kHz estéreo descartando vídeo (`-vn`)."""
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(source),
            "-vn",
        ]
        if audio_filter:
            cmd.extend(["-af", audio_filter])
        cmd.extend(
            [
                "-ar",
                "48000",
                "-ac",
                "2",
                "-c:a",
                "libopus",
                "-b:a",
                target.bitrate,
                "-vbr",
                "on",
                str(dest_path),
            ]
        )
        subprocess.run(cmd, check=True, capture_output=True, text=True)

    def _render_normalized_wav(
        self,
        source: Path,
        dest_wav: Path,
        audio_filter: str,
    ) -> None:
        """Aplica o filtro de normalização gravando em WAV PCM temporário para pós-corte."""
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(source),
            "-vn",
            "-af",
            audio_filter,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dest_wav),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)

    def _encode_loop_crossfade(
        self,
        normalized_wav: Path,
        dest_path: Path,
        target: LoudnessTarget,
        duration_sec: float,
    ) -> None:
        """Aplica tail-to-head crossfade usando 2 inputs separados com `asetpts=PTS-STARTPTS`."""
        body_end = round(duration_sec - self.loop_crossfade - 0.05, 3)
        filter_complex = (
            "[0:a]asetpts=PTS-STARTPTS[body];"
            "[1:a]asetpts=PTS-STARTPTS[tail];"
            f"[body][tail]acrossfade=d={self.loop_crossfade}:c1=tri:c2=tri"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            "0",
            "-t",
            str(body_end),
            "-i",
            str(normalized_wav),
            "-ss",
            str(body_end),
            "-i",
            str(normalized_wav),
            "-vn",
            "-filter_complex",
            filter_complex,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "libopus",
            "-b:a",
            target.bitrate,
            "-vbr",
            "on",
            str(dest_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        if dest_path.exists() and dest_path.stat().st_size <= 512:
            raise RuntimeError(
                f"Arquivo gerado por loop-crossfade ficou inválido/vazio: {dest_path.name}"
            )

    def _measure_encoded_lufs(self, encoded_path: Path, target: LoudnessTarget) -> float:
        """Mede o loudness real pós-encode, com fallback para o target configurado."""
        try:
            post_stats = self._measure_loudness(encoded_path, target, pad_short_sfx=False)
            measured = _parse_float(post_stats.get("input_i"))
            if measured is not None:
                return round(measured, 2)
        except (RuntimeError, subprocess.CalledProcessError):
            pass
        return round(target.integrated_lufs, 2)

    def process_file(
        self,
        source: Path,
        output_root: Path,
        relative_source: Path,
        asset_type: str,
        dry_run: bool = False,
    ) -> ProcessedAsset:
        """Normaliza um arquivo para OGG Opus preservando a hierarquia de pastas."""
        target = target_for_type(asset_type, self.music_lufs, self.sfx_lufs)
        rel_out = relative_source.with_suffix(".ogg")
        dest_path = output_root / rel_out

        asset_id = slugify_id(f"{asset_type}_{relative_source.stem}")
        title = clean_title(relative_source.stem)
        zone_id = infer_zone_id(relative_source) if asset_type == "music" else None

        if dry_run:
            return ProcessedAsset(
                asset_id=asset_id,
                title=title,
                asset_type=asset_type,
                relative_file=rel_out.as_posix(),
                source_relative_file=relative_source.as_posix(),
                duration_sec=None,
                loudness_lufs=target.integrated_lufs,
                zone_id=zone_id,
            )

        dest_path.parent.mkdir(parents=True, exist_ok=True)
        trim_needed = self._should_trim_silence(asset_type)
        apply_loop_xfade = self.loop_crossfade > 0.0 and asset_type in LOOP_TYPES

        with tempfile.TemporaryDirectory(prefix="warden_prep_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            work_input = source
            if trim_needed or apply_loop_xfade:
                work_wav = tmp_dir / "work.wav"
                self._prepare_working_wav(source, work_wav, trim_silence=trim_needed)
                work_input = work_wav

            work_duration = self._probe_duration(work_input)
            pad_short_sfx = (
                asset_type in SHORT_SFX_TYPES and work_duration is not None and work_duration < 3.0
            )
            stats = self._measure_loudness(work_input, target, pad_short_sfx=pad_short_sfx)
            linear_filter = self._build_loudnorm_pass2_filter(target, stats)

            if apply_loop_xfade:
                normalized_wav = tmp_dir / "normalized.wav"
                self._render_normalized_wav(work_input, normalized_wav, linear_filter)
                norm_duration = self._probe_duration(normalized_wav) or work_duration
                if norm_duration is not None and norm_duration > (self.loop_crossfade * 2.0 + 0.5):
                    self._encode_loop_crossfade(normalized_wav, dest_path, target, norm_duration)
                else:
                    self._encode_opus_from_source(normalized_wav, dest_path, target)
            else:
                self._encode_opus_from_source(
                    work_input,
                    dest_path,
                    target,
                    audio_filter=linear_filter,
                )

        real_lufs = self._measure_encoded_lufs(dest_path, target)
        return ProcessedAsset(
            asset_id=asset_id,
            title=title,
            asset_type=asset_type,
            relative_file=rel_out.as_posix(),
            source_relative_file=relative_source.as_posix(),
            duration_sec=self._probe_duration(dest_path),
            loudness_lufs=real_lufs,
            zone_id=zone_id,
        )


def load_sources_metadata(metadata_path: Path | None) -> dict[str, dict[str, Any]]:
    """Carrega `sources_metadata.json` indexado pelo caminho relativo ou nome de arquivo."""
    if not metadata_path or not metadata_path.exists():
        return {}
    raw = json.loads(metadata_path.read_text(encoding="utf-8"))
    entries = raw if isinstance(raw, list) else raw.get("items", [])
    index: dict[str, dict[str, Any]] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        local_file = str(item.get("local_file") or "").replace("\\", "/")
        if local_file:
            index[local_file] = item
            index[Path(local_file).with_suffix(".ogg").as_posix()] = item
            index[Path(local_file).stem] = item
    return index


class ManifestDraftBuilder:
    """Gera ou atualiza o rascunho de `library.yaml` com conformidade TASL CC-BY 4.0."""

    def __init__(
        self,
        manifest_path: Path,
        sources_metadata_path: Path | None = None,
    ) -> None:
        """Inicializa o construtor apontando para `library.yaml` e sidecar opcional."""
        self.manifest_path = manifest_path
        self.sources_metadata = load_sources_metadata(sources_metadata_path)

    def _build_credit(self, asset: ProcessedAsset) -> dict[str, Any]:
        """Monta o bloco `credit` TASL preenchendo proveniência do sidecar quando existir."""
        meta = (
            self.sources_metadata.get(asset.source_relative_file)
            or self.sources_metadata.get(asset.relative_file)
            or self.sources_metadata.get(Path(asset.relative_file).stem)
            or {}
        )
        credit: dict[str, Any] = {
            "author": meta.get("author") or "TODO: preencher autor",
            "source_url": meta.get("source_url") or "TODO: preencher URL da fonte",
            "license": meta.get("license") or "TODO: CC0 / CC-BY 4.0",
            "license_url": meta.get("license_url") or None,
            "modified": True,
            "modification_note": MODIFICATION_NOTE,
        }
        return credit

    @staticmethod
    def _build_default_environments(assets: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Gera ambientes iniciais a partir dos assets `ambience` e anexa até 5 elementos."""
        ambiences = [item for item in assets if item.get("type") == "ambience"]
        if not ambiences:
            return []

        element_assets = [item for item in assets if item.get("type") == "element"][:5]
        environments: list[dict[str, Any]] = []
        for idx, amb in enumerate(ambiences):
            env_elements: list[dict[str, Any]] = []
            if idx == 0:
                for elem in element_assets:
                    env_elements.append(
                        {
                            "id": elem["id"],
                            "name": elem["title"],
                            "asset_id": elem["id"],
                            "default_gain": 0.7,
                        }
                    )
            environments.append(
                {
                    "id": slugify_id(amb["id"].removeprefix("ambience_")),
                    "name": amb["title"],
                    "category": "ship",
                    "tags": [],
                    "variants": {"normal": amb["id"]},
                    "elements": env_elements,
                }
            )
        return environments

    def write_or_merge(self, processed_assets: list[ProcessedAsset]) -> Path:
        """Cria `library.yaml` ou mescla novos assets preservando edições manuais."""
        if self.manifest_path.exists():
            data = yaml.safe_load(self.manifest_path.read_text(encoding="utf-8")) or {}
        else:
            data = {
                "schema_version": 1,
                "zones": DEFAULT_ZONES,
                "environments": [],
                "assets": [],
            }

        existing_by_id: dict[str, dict[str, Any]] = {
            item["id"]: item for item in data.get("assets", []) if "id" in item
        }

        for asset in processed_assets:
            meta = (
                self.sources_metadata.get(asset.source_relative_file)
                or self.sources_metadata.get(asset.relative_file)
                or self.sources_metadata.get(Path(asset.relative_file).stem)
                or {}
            )
            title = clean_title(Path(str(meta.get("title") or asset.title)).stem)
            if asset.asset_id in existing_by_id:
                existing = existing_by_id[asset.asset_id]
                existing["file"] = asset.relative_file
                existing["duration_sec"] = asset.duration_sec
                existing["loudness_lufs"] = asset.loudness_lufs
                existing.setdefault("gain_db", 0.0)
                if asset.zone_id and not existing.get("zone_id"):
                    existing["zone_id"] = asset.zone_id
                if meta and str(existing.get("credit", {}).get("author", "")).startswith("TODO:"):
                    existing["credit"] = self._build_credit(asset)
            else:
                entry: dict[str, Any] = {
                    "id": asset.asset_id,
                    "title": title,
                    "file": asset.relative_file,
                    "type": asset.asset_type,
                    "tags": [],
                    "duration_sec": asset.duration_sec,
                    "loudness_lufs": asset.loudness_lufs,
                    "gain_db": 0.0,
                    "credit": self._build_credit(asset),
                }
                if asset.asset_type == "music":
                    entry["zone_id"] = asset.zone_id or "paranoia"
                elif asset.asset_type in SHORT_SFX_TYPES:
                    entry["category"] = "ship_mech"
                    entry["duck_music"] = asset.asset_type == "stinger"
                existing_by_id[asset.asset_id] = entry

        data["assets"] = list(existing_by_id.values())
        if not data.get("environments"):
            data["environments"] = self._build_default_environments(data["assets"])

        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest_path.write_text(
            yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return self.manifest_path


def collect_audio_files(input_path: Path) -> list[tuple[Path, Path]]:
    """Coleta arquivos de áudio suportados retornando pares `(caminho_abs, caminho_rel)`."""
    if input_path.is_file():
        return [(input_path, Path(input_path.name))]

    files: list[tuple[Path, Path]] = []
    for path in sorted(input_path.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append((path, path.relative_to(input_path)))
    return files


def parse_args() -> argparse.Namespace:
    """Interpreta os argumentos CLI do utilitário de preparação de áudio."""
    parser = argparse.ArgumentParser(
        description="Normaliza loudness (NF9) e converte áudios para OGG Opus."
    )
    parser.add_argument("--input", "-i", type=Path, required=True, help="Pasta ou arquivo fonte.")
    parser.add_argument("--output", "-o", type=Path, required=True, help="Pasta de saída do kit.")
    parser.add_argument(
        "--type",
        default="sfx",
        choices=["music", "ambience", "variant", "element", "layer", "sfx", "stinger"],
        help="Tipo padrão caso não possa ser inferido pela subpasta.",
    )
    parser.add_argument("--music-lufs", type=float, default=-16.0, help="Alvo LUFS música/amb.")
    parser.add_argument("--sfx-lufs", type=float, default=-14.0, help="Alvo LUFS SFX/stinger.")
    parser.add_argument(
        "--trim-silence",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Remove silêncio nas pontas (padrão: ativo para sfx/stinger).",
    )
    parser.add_argument(
        "--loop-crossfade",
        type=float,
        default=0.0,
        help="Duração em segundos do tail-to-head crossfade para loops contínuos.",
    )
    parser.add_argument(
        "--sources-metadata",
        type=Path,
        default=None,
        help="Caminho opcional para sources_metadata.json (autodetectado em --input).",
    )
    parser.add_argument(
        "--generate-manifest",
        action="store_true",
        help="Gera ou atualiza `library.yaml` na pasta de saída.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Simula sem executar o FFmpeg.")
    return parser.parse_args()


def main() -> None:
    """Executa o fluxo de normalização em lote e geração opcional de `library.yaml`."""
    args = parse_args()
    pairs = collect_audio_files(args.input)
    if not pairs:
        print(f"Nenhum arquivo de áudio suportado encontrado em {args.input}.")
        return

    normalizer = AudioNormalizer(
        music_lufs=args.music_lufs,
        sfx_lufs=args.sfx_lufs,
        trim_silence=args.trim_silence,
        loop_crossfade=args.loop_crossfade,
    )
    processed: list[ProcessedAsset] = []

    for abs_path, rel_path in pairs:
        asset_type = infer_asset_type(rel_path, args.type)
        result = normalizer.process_file(
            source=abs_path,
            output_root=args.output,
            relative_source=rel_path,
            asset_type=asset_type,
            dry_run=args.dry_run,
        )
        processed.append(result)
        mode = "[DRY-RUN]" if args.dry_run else "[OK]"
        print(
            f"{mode} {rel_path.as_posix()} -> {result.relative_file} "
            f"(type={result.asset_type}, lufs={result.loudness_lufs}, "
            f"dur={result.duration_sec}s)"
        )

    if args.generate_manifest and not args.dry_run:
        metadata_path = args.sources_metadata
        if metadata_path is None and args.input.is_dir():
            candidate = args.input / "sources_metadata.json"
            if candidate.exists():
                metadata_path = candidate
        manifest_path = ManifestDraftBuilder(
            args.output / "library.yaml",
            sources_metadata_path=metadata_path,
        ).write_or_merge(processed)
        print(f"\nManifest atualizado em: {manifest_path}")


if __name__ == "__main__":
    main()
