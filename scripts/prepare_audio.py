"""Utilitário CLI de normalização de loudness e curadoria do kit de áudio (A7 / NF9).

Funcionalidades principais:
1. Normaliza loudness via FFmpeg `loudnorm` em 2 passes:
   - Música, Ambientes, Variantes, Elementos e Camadas -> -16 LUFS (True Peak -1.5 dBTP)
   - SFX e Stingers -> -14 LUFS (True Peak -1.0 dBTP)
2. Converte para OGG Opus (`libopus`, 48 kHz) para eliminar encoder padding de MP3 (B6).
3. Opcionalmente gera um rascunho de `library.yaml` com IDs normalizados, durações
   e campos de licença (`credit`) prontos para revisão do PM.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".ogg", ".opus", ".flac", ".m4a", ".aac"}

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
    duration_sec: float | None
    target_lufs: float


def slugify_id(text: str) -> str:
    """Converte um nome de arquivo em um slug seguro (`^[a-z0-9][a-z0-9_-]*$`)."""
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", normalized.lower()).strip("_")
    if not slug or not slug[0].isalnum():
        return f"asset_{slug}"
    return slug


def infer_asset_type(relative_path: Path, fallback_type: str) -> str:
    """Infere o tipo do asset com base nos nomes das subpastas do caminho relativo."""
    for part in relative_path.parts[:-1]:
        mapped = FOLDER_TYPE_MAP.get(part.lower())
        if mapped:
            return mapped
    return fallback_type


def target_for_type(asset_type: str, music_lufs: float, sfx_lufs: float) -> LoudnessTarget:
    """Retorna o alvo de loudness e bitrate apropriado para o tipo de asset."""
    if asset_type in {"sfx", "stinger"}:
        return LoudnessTarget(
            integrated_lufs=sfx_lufs,
            true_peak_db=-1.0,
            lra=7.0,
            bitrate="96k",
        )
    return LoudnessTarget(
        integrated_lufs=music_lufs,
        true_peak_db=-1.5,
        lra=11.0,
        bitrate="128k",
    )


class AudioNormalizer:
    """Encapsula a normalização em 2 passes (FFmpeg loudnorm) e leitura de metadados."""

    def __init__(self, music_lufs: float = -16.0, sfx_lufs: float = -14.0) -> None:
        """Inicializa o normalizador verificando a disponibilidade de ffmpeg/ffprobe."""
        self.music_lufs = music_lufs
        self.sfx_lufs = sfx_lufs
        self._ensure_ffmpeg()

    @staticmethod
    def _ensure_ffmpeg() -> None:
        """Garante que `ffmpeg` está acessível no PATH."""
        if not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg não encontrado no PATH. Instale o FFmpeg para continuar.")

    def _measure_loudness(self, source: Path, target: LoudnessTarget) -> dict[str, str]:
        """Executa o Passe 1 do filtro `loudnorm` e extrai o JSON de medição."""
        filter_str = (
            f"loudnorm=I={target.integrated_lufs}:TP={target.true_peak_db}"
            f":LRA={target.lra}:print_format=json"
        )
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(source),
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
        title = relative_source.stem.replace("_", " ").replace("-", " ").strip().title()

        if dry_run:
            return ProcessedAsset(
                asset_id=asset_id,
                title=title,
                asset_type=asset_type,
                relative_file=rel_out.as_posix(),
                duration_sec=None,
                target_lufs=target.integrated_lufs,
            )

        dest_path.parent.mkdir(parents=True, exist_ok=True)
        stats = self._measure_loudness(source, target)
        linear_filter = (
            f"loudnorm=I={target.integrated_lufs}:TP={target.true_peak_db}:LRA={target.lra}"
            f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
            f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
            f":offset={stats['target_offset']}:linear=true"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(source),
            "-af",
            linear_filter,
            "-ar",
            "48000",
            "-c:a",
            "libopus",
            "-b:a",
            target.bitrate,
            "-vbr",
            "on",
            str(dest_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)

        return ProcessedAsset(
            asset_id=asset_id,
            title=title,
            asset_type=asset_type,
            relative_file=rel_out.as_posix(),
            duration_sec=self._probe_duration(dest_path),
            target_lufs=target.integrated_lufs,
        )


class ManifestDraftBuilder:
    """Gera ou atualiza o rascunho de `library.yaml` para curadoria do kit."""

    def __init__(self, manifest_path: Path) -> None:
        """Inicializa o construtor apontando para o arquivo `library.yaml` de destino."""
        self.manifest_path = manifest_path

    def write_or_merge(self, processed_assets: list[ProcessedAsset]) -> Path:
        """Cria `library.yaml` ou mescla novos assets preservando créditos já preenchidos."""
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
            if asset.asset_id in existing_by_id:
                existing_by_id[asset.asset_id]["file"] = asset.relative_file
                existing_by_id[asset.asset_id]["duration_sec"] = asset.duration_sec
                existing_by_id[asset.asset_id]["loudness_lufs"] = asset.target_lufs
            else:
                entry: dict[str, Any] = {
                    "id": asset.asset_id,
                    "title": asset.title,
                    "file": asset.relative_file,
                    "type": asset.asset_type,
                    "tags": [],
                    "duration_sec": asset.duration_sec,
                    "loudness_lufs": asset.target_lufs,
                    "credit": {
                        "author": "TODO: preencher autor",
                        "source_url": "TODO: preencher URL da fonte",
                        "license": "TODO: CC0 / CC-BY 4.0",
                    },
                }
                if asset.asset_type == "music":
                    entry["zone_id"] = "paranoia"
                elif asset.asset_type in {"sfx", "stinger"}:
                    entry["category"] = "ship_mech"
                    entry["duck_music"] = asset.asset_type == "stinger"
                existing_by_id[asset.asset_id] = entry

        data["assets"] = list(existing_by_id.values())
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

    normalizer = AudioNormalizer(music_lufs=args.music_lufs, sfx_lufs=args.sfx_lufs)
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
            f"(type={result.asset_type}, target={result.target_lufs} LUFS, "
            f"dur={result.duration_sec}s)"
        )

    if args.generate_manifest and not args.dry_run:
        manifest_path = ManifestDraftBuilder(args.output / "library.yaml").write_or_merge(processed)
        print(f"\nManifest atualizado em: {manifest_path}")


if __name__ == "__main__":
    main()
