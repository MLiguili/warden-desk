"""Utilitário CLI de ingestão incremental (`drop folder`) para packs de áudio.

Fluxo principal:
1. Varre uma pasta `inbox/` organizada por subpastas (ex.: `music/combat/`,
   `ambience/`, `elements/`, `layers/`, `sfx/alert_combat/`, `stingers/`).
2. Reaproveita o pipeline do `scripts/prepare_audio.py` (OGG Opus 48 kHz,
   `-16/-14 LUFS`, `-2.0 dBTP`, `--trim-silence` automático em SFX/stingers e
   `--loop-crossfade 2.0` com poda opcional `<= 90 s` para loops contínuos).
3. Preenche créditos automaticamente por `--source` (`tabletop-audio`, `sonniss`,
   `incompetech`, `white-bat`, `freesound`), overrides CLI e/ou
   `sources_metadata.json`.
4. Mescla incrementalmente os novos ativos em `library.yaml` preservando 100%
   dos assets, zonas e `environments` existentes, sem duplicar IDs.
5. Opcionalmente dispara `POST /api/library/reload` no servidor local.
"""

from __future__ import annotations

import argparse
import copy
import os
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

try:
    from scripts.prepare_audio import (
        DEFAULT_ZONES,
        LOOP_TYPES,
        SHORT_SFX_TYPES,
        AudioNormalizer,
        ProcessedAsset,
        clean_title,
        collect_audio_files,
        infer_asset_type,
        infer_zone_id,
        load_sources_metadata,
        slugify_id,
    )
except ModuleNotFoundError:
    _SCRIPT_DIR = Path(__file__).resolve().parent
    if str(_SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(_SCRIPT_DIR))
    from prepare_audio import (
        DEFAULT_ZONES,
        LOOP_TYPES,
        SHORT_SFX_TYPES,
        AudioNormalizer,
        ProcessedAsset,
        clean_title,
        collect_audio_files,
        infer_asset_type,
        infer_zone_id,
        load_sources_metadata,
        slugify_id,
    )

DEFAULT_INBOX_DIR = Path(r"C:\Audio\warden-kit-m0\inbox")
DEFAULT_OUTPUT_DIR = Path(r"C:\Audio\warden-kit-m0\processed")
DEFAULT_API_URL = "http://127.0.0.1:8420"
DEFAULT_MAX_LOOP_DURATION_SEC = 90.0
DEFAULT_LOOP_CROSSFADE_SEC = 2.0
IMPORT_MODIFICATION_NOTE = (
    "Normalizado (EBU R128) e transcodificado para OGG Opus 48 kHz via import_drop.py"
)


@dataclass(frozen=True)
class SourceCreditPreset:
    """Metadados padrão de atribuição associados a uma fonte conhecida."""

    author: str
    source_url: str
    license: str
    license_url: str


SOURCE_PRESETS: dict[str, SourceCreditPreset] = {
    "tabletop-audio": SourceCreditPreset(
        author="Tim / Tabletop Audio",
        source_url="https://tabletopaudio.com/",
        license="CC-BY-NC-ND 4.0",
        license_url="https://creativecommons.org/licenses/by-nc-nd/4.0/",
    ),
    "sonniss": SourceCreditPreset(
        author="Sonniss GDC Game Audio Bundle",
        source_url="https://sonniss.com/gameaudiogdc/",
        license="Royalty-Free (Sonniss GDC License)",
        license_url="https://sonniss.com/gameaudiogdc/",
    ),
    "incompetech": SourceCreditPreset(
        author="Kevin MacLeod (incompetech.com)",
        source_url="https://incompetech.com/music/royalty-free/",
        license="CC-BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
    ),
    "white-bat": SourceCreditPreset(
        author="Karl Casey @ White Bat Audio",
        source_url="https://whitebataudio.com/",
        license="Royalty-Free (White Bat Audio)",
        license_url="https://whitebataudio.com/",
    ),
    "freesound": SourceCreditPreset(
        author="Freesound Contributor",
        source_url="https://freesound.org/",
        license="CC-BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
    ),
}

SFX_CATEGORY_MAP: dict[str, str] = {
    "ship_mech": "ship_mech",
    "ship": "ship_mech",
    "nave": "ship_mech",
    "mech": "ship_mech",
    "mecanico": "ship_mech",
    "alert_combat": "alert_combat",
    "alert": "alert_combat",
    "alerta": "alert_combat",
    "combat": "alert_combat",
    "combate": "alert_combat",
    "creature_horror": "creature_horror",
    "creature": "creature_horror",
    "criatura": "creature_horror",
    "horror": "creature_horror",
    "human": "human",
    "humano": "human",
    "voz": "human",
    "voice": "human",
    "ambience": "ambience",
    "ambiente": "ambience",
}

ENV_CATEGORY_MAP: dict[str, str] = {
    "ship": "ship",
    "nave": "ship",
    "station": "station",
    "estacao": "station",
    "surface": "surface",
    "superficie": "surface",
    "planeta": "surface",
    "custom": "custom",
    "personalizado": "custom",
}


@dataclass(frozen=True)
class CreditOptions:
    """Opções de atribuição fornecidas pela CLI para preencher `credit`."""

    source: str | None = None
    author: str | None = None
    license: str | None = None
    source_url: str | None = None
    license_url: str | None = None


@dataclass(frozen=True)
class DropItem:
    """Arquivo descoberto na pasta `inbox/` com metadados inferidos por caminho."""

    source_path: Path
    relative_path: Path
    asset_type: str
    zone_id: str | None
    sfx_category: str | None
    env_category: str | None

    @property
    def target_relative_file(self) -> str:
        """Retorna o caminho relativo final `.ogg` no diretório processado."""
        return self.relative_path.with_suffix(".ogg").as_posix()


@dataclass(frozen=True)
class PreparedDropAsset:
    """Ativo normalizado acompanhado dos metadados necessários para mesclagem."""

    processed: ProcessedAsset
    sfx_category: str | None = None
    env_category: str | None = None
    metadata_entry: dict[str, Any] | None = None


@dataclass(frozen=True)
class MergeSummary:
    """Resumo estruturado da execução de importação e mesclagem no `library.yaml`."""

    manifest_path: Path
    added_ids: list[str] = field(default_factory=list)
    updated_ids: list[str] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)
    added_environment_ids: list[str] = field(default_factory=list)
    dry_run: bool = False


@dataclass(frozen=True)
class ReloadResult:
    """Resultado da chamada opcional a `POST /api/library/reload`."""

    ok: bool
    status_code: int | None
    message: str


def _normalize_token(text: str) -> str:
    """Remove acentos e converte texto para minúsculas para casar nomes de subpastas."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()


def infer_sfx_category(relative_path: Path, asset_type: str) -> str:
    """Infere a categoria de SFX/stinger pelas subpastas do caminho relativo.

    Ignora o segmento literal `ambience` quando o arquivo está fora de `sfx/`
    para não confundir pastas superiores. Usa `alert_combat` como padrão de
    stingers e `ship_mech` para SFX sem subpasta específica.
    """
    parts = [_normalize_token(part) for part in relative_path.parts[:-1]]
    for part in reversed(parts):
        if part in {"sfx", "stinger", "stingers"}:
            continue
        mapped = SFX_CATEGORY_MAP.get(part)
        if mapped:
            return mapped
    return "alert_combat" if asset_type == "stinger" else "ship_mech"


def infer_environment_category(relative_path: Path) -> str:
    """Infere a categoria de ambiente (`ship|station|surface|custom`) pela subpasta."""
    parts = [_normalize_token(part) for part in relative_path.parts[:-1]]
    for part in reversed(parts):
        if part in {"ambience", "ambiente", "ambientes"}:
            continue
        mapped = ENV_CATEGORY_MAP.get(part)
        if mapped:
            return mapped
    return "ship"


def _pick_non_empty(*values: Any) -> str | None:
    """Retorna o primeiro valor string não vazio entre os candidatos informados."""
    for value in values:
        if value is not None:
            text = str(value).strip()
            if text:
                return text
    return None


def build_credit_block(
    options: CreditOptions,
    metadata_entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Monta o bloco `credit` TASL com precedência metadata > CLI > preset > TODO."""
    meta = metadata_entry or {}
    preset = SOURCE_PRESETS.get(options.source or "")

    author = (
        _pick_non_empty(
            meta.get("author"),
            options.author,
            preset.author if preset else None,
        )
        or "TODO: preencher autor"
    )
    source_url = (
        _pick_non_empty(
            meta.get("source_url"),
            options.source_url,
            preset.source_url if preset else None,
        )
        or "TODO: preencher URL da fonte"
    )
    license_name = (
        _pick_non_empty(
            meta.get("license"),
            options.license,
            preset.license if preset else None,
        )
        or "TODO: CC0 / CC-BY 4.0"
    )
    license_url = _pick_non_empty(
        meta.get("license_url"),
        options.license_url,
        preset.license_url if preset else None,
    )

    return {
        "author": author,
        "source_url": source_url,
        "license": license_name,
        "license_url": license_url,
        "modified": True,
        "modification_note": IMPORT_MODIFICATION_NOTE,
    }


def generate_unique_id(base_id: str, existing_ids: set[str]) -> str:
    """Retorna `base_id` se estiver livre ou aplica sufixo incremental (`_2`, `_3`, ...)."""
    if base_id not in existing_ids:
        return base_id
    counter = 2
    while f"{base_id}_{counter}" in existing_ids:
        counter += 1
    return f"{base_id}_{counter}"


def prune_loop_if_needed(
    source: Path,
    tmp_dir: Path,
    asset_type: str,
    max_loop_duration: float,
) -> Path:
    """Poda arquivos de loop contínuo que ultrapassem `max_loop_duration` segundos.

    Gera um WAV PCM 48 kHz estéreo temporário com `-vn` e `-t <limite>` sem
    alterar o arquivo original em `inbox/`. Para música, SFX ou arquivos já
    dentro do limite, retorna `source` inalterado.
    """
    if asset_type not in LOOP_TYPES or max_loop_duration <= 0:
        return source

    duration = AudioNormalizer._probe_duration(source)
    if duration is None or duration <= max_loop_duration:
        return source

    pruned_wav = tmp_dir / f"pruned_{slugify_id(source.stem)}.wav"
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source),
        "-vn",
        "-t",
        str(max_loop_duration),
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(pruned_wav),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return pruned_wav


def trigger_library_reload(api_url: str, timeout: float = 5.0) -> ReloadResult:
    """Dispara `POST /api/library/reload` no servidor local sem abortar em modo offline."""
    endpoint = f"{api_url.rstrip('/')}/api/library/reload"
    request = urllib.request.Request(endpoint, data=b"", method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status_code = getattr(response, "status", response.getcode())
            return ReloadResult(
                ok=200 <= status_code < 300,
                status_code=status_code,
                message=f"Reload solicitado com sucesso ({status_code}) em {endpoint}.",
            )
    except urllib.error.HTTPError as exc:
        return ReloadResult(
            ok=False,
            status_code=exc.code,
            message=f"Servidor respondeu HTTP {exc.code} em {endpoint}.",
        )
    except (urllib.error.URLError, OSError) as exc:
        return ReloadResult(
            ok=False,
            status_code=None,
            message=f"Servidor indisponível em {endpoint}: {exc}",
        )


def _lookup_metadata(
    sources_metadata: dict[str, dict[str, Any]],
    relative_source: str,
    relative_output: str,
) -> dict[str, Any] | None:
    """Busca metadados de origem no sidecar `sources_metadata.json` por caminho ou stem."""
    return (
        sources_metadata.get(relative_source)
        or sources_metadata.get(relative_output)
        or sources_metadata.get(Path(relative_output).stem)
    )


class IncrementalManifestMerger:
    """Mescla novos ativos no `library.yaml` preservando 100% das entradas existentes."""

    def __init__(
        self,
        manifest_path: Path,
        credit_options: CreditOptions,
        overwrite_existing: bool = False,
        register_environments: bool = True,
    ) -> None:
        """Inicializa o mesclador apontando para o manifesto alvo e regras de crédito."""
        self.manifest_path = manifest_path
        self.credit_options = credit_options
        self.overwrite_existing = overwrite_existing
        self.register_environments = register_environments

    def _load_manifest_data(self) -> dict[str, Any]:
        """Carrega o manifesto atual ou inicializa estrutura válida vazia."""
        if not self.manifest_path.exists():
            return {
                "schema_version": 1,
                "zones": copy.deepcopy(DEFAULT_ZONES),
                "environments": [],
                "assets": [],
            }

        raw = yaml.safe_load(self.manifest_path.read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            raise ValueError(f"Manifesto inválido (esperado objeto YAML): {self.manifest_path}")

        data = copy.deepcopy(raw)
        data.setdefault("schema_version", 1)
        data.setdefault("zones", copy.deepcopy(DEFAULT_ZONES))
        data.setdefault("environments", [])
        data.setdefault("assets", [])
        return data

    def load_existing_files(self) -> set[str]:
        """Retorna o conjunto de caminhos relativos (`file`) já catalogados no manifesto."""
        data = self._load_manifest_data()
        return {
            str(entry.get("file", "")).replace("\\", "/")
            for entry in data.get("assets", [])
            if isinstance(entry, dict) and entry.get("file")
        }

    def _build_new_asset_entry(
        self,
        item: PreparedDropAsset,
        unique_id: str,
    ) -> dict[str, Any]:
        """Constrói o dicionário YAML de um novo asset compatível com `CatalogService`."""
        processed = item.processed
        meta = item.metadata_entry or {}
        title_source = str(meta.get("title") or processed.title)
        title = clean_title(Path(title_source).stem) if meta.get("title") else processed.title

        entry: dict[str, Any] = {
            "id": unique_id,
            "title": title,
            "file": processed.relative_file,
            "type": processed.asset_type,
            "tags": [],
            "duration_sec": processed.duration_sec,
            "loudness_lufs": processed.loudness_lufs,
            "gain_db": 0.0,
            "credit": build_credit_block(self.credit_options, meta),
        }
        if processed.asset_type == "music":
            entry["zone_id"] = processed.zone_id or "paranoia"
        elif processed.asset_type in SHORT_SFX_TYPES:
            entry["category"] = item.sfx_category or (
                "alert_combat" if processed.asset_type == "stinger" else "ship_mech"
            )
            entry["duck_music"] = processed.asset_type == "stinger"
        return entry

    def _write_atomic(self, data: dict[str, Any]) -> None:
        """Grava o manifesto YAML de forma atômica no mesmo diretório do arquivo alvo."""
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".library_merge_",
            suffix=".yaml.tmp",
            dir=str(self.manifest_path.parent),
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(serialized)
            tmp_path.replace(self.manifest_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    def merge(self, prepared_assets: list[PreparedDropAsset]) -> MergeSummary:
        """Mescla os ativos preparados preservando ordem, assets e ambientes existentes."""
        data = self._load_manifest_data()
        assets: list[dict[str, Any]] = data["assets"]
        environments: list[dict[str, Any]] = data["environments"]

        existing_files: dict[str, dict[str, Any]] = {
            str(entry.get("file", "")).replace("\\", "/"): entry
            for entry in assets
            if isinstance(entry, dict) and entry.get("file")
        }
        existing_ids: set[str] = {
            str(entry["id"]) for entry in assets if isinstance(entry, dict) and entry.get("id")
        }
        existing_env_ids: set[str] = {
            str(env["id"]) for env in environments if isinstance(env, dict) and env.get("id")
        }
        referenced_env_assets: set[str] = {
            str(asset_id)
            for env in environments
            if isinstance(env, dict)
            for asset_id in (env.get("variants") or {}).values()
            if asset_id
        }

        added_ids: list[str] = []
        updated_ids: list[str] = []
        skipped_files: list[str] = []
        added_environment_ids: list[str] = []

        for item in prepared_assets:
            rel_file = item.processed.relative_file.replace("\\", "/")
            if rel_file in existing_files:
                if not self.overwrite_existing:
                    skipped_files.append(rel_file)
                    continue
                existing = existing_files[rel_file]
                existing["duration_sec"] = item.processed.duration_sec
                existing["loudness_lufs"] = item.processed.loudness_lufs
                current_author = str((existing.get("credit") or {}).get("author", ""))
                if current_author.startswith("TODO:"):
                    existing["credit"] = build_credit_block(
                        self.credit_options,
                        item.metadata_entry,
                    )
                updated_ids.append(str(existing.get("id", rel_file)))
                continue

            unique_id = generate_unique_id(item.processed.asset_id, existing_ids)
            existing_ids.add(unique_id)
            new_entry = self._build_new_asset_entry(item, unique_id)
            assets.append(new_entry)
            existing_files[rel_file] = new_entry
            added_ids.append(unique_id)

            if (
                self.register_environments
                and item.processed.asset_type == "ambience"
                and unique_id not in referenced_env_assets
            ):
                base_env_id = slugify_id(unique_id.removeprefix("ambience_"))
                env_id = generate_unique_id(base_env_id, existing_env_ids)
                existing_env_ids.add(env_id)
                environments.append(
                    {
                        "id": env_id,
                        "name": new_entry["title"],
                        "category": item.env_category or "ship",
                        "tags": [],
                        "variants": {"normal": unique_id},
                        "elements": [],
                    }
                )
                referenced_env_assets.add(unique_id)
                added_environment_ids.append(env_id)

        self._write_atomic(data)
        return MergeSummary(
            manifest_path=self.manifest_path,
            added_ids=added_ids,
            updated_ids=updated_ids,
            skipped_files=skipped_files,
            added_environment_ids=added_environment_ids,
            dry_run=False,
        )


class DropImporter:
    """Orquestra varredura de `inbox/`, normalização, poda e mesclagem incremental."""

    def __init__(
        self,
        inbox_dir: Path,
        output_dir: Path,
        credit_options: CreditOptions,
        default_type: str = "sfx",
        music_lufs: float = -16.0,
        sfx_lufs: float = -14.0,
        trim_silence: bool | None = None,
        loop_crossfade: float = DEFAULT_LOOP_CROSSFADE_SEC,
        max_loop_duration: float = DEFAULT_MAX_LOOP_DURATION_SEC,
        overwrite_existing: bool = False,
        register_environments: bool = True,
        sources_metadata_path: Path | None = None,
    ) -> None:
        """Inicializa o importador com caminhos, alvos de loudness e regras de crédito."""
        self.inbox_dir = inbox_dir
        self.output_dir = output_dir
        self.credit_options = credit_options
        self.default_type = default_type
        self.music_lufs = music_lufs
        self.sfx_lufs = sfx_lufs
        self.trim_silence = trim_silence
        self.loop_crossfade = max(0.0, loop_crossfade)
        self.max_loop_duration = max(0.0, max_loop_duration)
        self.overwrite_existing = overwrite_existing
        self.register_environments = register_environments

        metadata_path = sources_metadata_path
        if metadata_path is None and inbox_dir.is_dir():
            candidate = inbox_dir / "sources_metadata.json"
            if candidate.exists():
                metadata_path = candidate
        self.sources_metadata = load_sources_metadata(metadata_path)
        self.merger = IncrementalManifestMerger(
            manifest_path=output_dir / "library.yaml",
            credit_options=credit_options,
            overwrite_existing=overwrite_existing,
            register_environments=register_environments,
        )

    def scan_inbox(self) -> list[DropItem]:
        """Varre `inbox_dir` retornando itens com tipo, zona e categorias inferidos."""
        pairs = collect_audio_files(self.inbox_dir)
        items: list[DropItem] = []
        for abs_path, rel_path in pairs:
            asset_type = infer_asset_type(rel_path, self.default_type)
            zone_id = infer_zone_id(rel_path) if asset_type == "music" else None
            sfx_category = (
                infer_sfx_category(rel_path, asset_type) if asset_type in SHORT_SFX_TYPES else None
            )
            env_category = (
                infer_environment_category(rel_path) if asset_type == "ambience" else None
            )
            items.append(
                DropItem(
                    source_path=abs_path,
                    relative_path=rel_path,
                    asset_type=asset_type,
                    zone_id=zone_id,
                    sfx_category=sfx_category,
                    env_category=env_category,
                )
            )
        return items

    def _simulate_dry_run(
        self,
        items: list[DropItem],
        existing_files: set[str],
    ) -> MergeSummary:
        """Simula a ingestão sem executar FFmpeg nem alterar disco ou `library.yaml`."""
        manifest_data = self.merger._load_manifest_data()
        existing_ids = {
            str(entry["id"])
            for entry in manifest_data.get("assets", [])
            if isinstance(entry, dict) and entry.get("id")
        }
        added_ids: list[str] = []
        updated_ids: list[str] = []
        skipped_files: list[str] = []
        added_env_ids: list[str] = []
        existing_env_ids = {
            str(env["id"])
            for env in manifest_data.get("environments", [])
            if isinstance(env, dict) and env.get("id")
        }

        for item in items:
            rel_file = item.target_relative_file
            if rel_file in existing_files:
                if self.overwrite_existing:
                    updated_ids.append(slugify_id(f"{item.asset_type}_{item.relative_path.stem}"))
                else:
                    skipped_files.append(rel_file)
                continue

            base_id = slugify_id(f"{item.asset_type}_{item.relative_path.stem}")
            unique_id = generate_unique_id(base_id, existing_ids)
            existing_ids.add(unique_id)
            added_ids.append(unique_id)
            if self.register_environments and item.asset_type == "ambience":
                env_id = generate_unique_id(
                    slugify_id(unique_id.removeprefix("ambience_")),
                    existing_env_ids,
                )
                existing_env_ids.add(env_id)
                added_env_ids.append(env_id)

        return MergeSummary(
            manifest_path=self.merger.manifest_path,
            added_ids=added_ids,
            updated_ids=updated_ids,
            skipped_files=skipped_files,
            added_environment_ids=added_env_ids,
            dry_run=True,
        )

    def run(self, dry_run: bool = False) -> MergeSummary:
        """Executa o pipeline completo de ingestão incremental e mesclagem no manifesto."""
        items = self.scan_inbox()
        existing_files = self.merger.load_existing_files()

        if dry_run:
            return self._simulate_dry_run(items, existing_files)

        to_process: list[DropItem] = []
        pre_skipped: list[str] = []
        for item in items:
            if item.target_relative_file in existing_files and not self.overwrite_existing:
                pre_skipped.append(item.target_relative_file)
            else:
                to_process.append(item)

        if not to_process:
            return MergeSummary(
                manifest_path=self.merger.manifest_path,
                skipped_files=pre_skipped,
                dry_run=False,
            )

        normalizer = AudioNormalizer(
            music_lufs=self.music_lufs,
            sfx_lufs=self.sfx_lufs,
            trim_silence=self.trim_silence,
            loop_crossfade=self.loop_crossfade,
        )

        prepared_assets: list[PreparedDropAsset] = []
        with tempfile.TemporaryDirectory(prefix="warden_drop_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            for item in to_process:
                effective_source = prune_loop_if_needed(
                    source=item.source_path,
                    tmp_dir=tmp_dir,
                    asset_type=item.asset_type,
                    max_loop_duration=self.max_loop_duration,
                )
                processed = normalizer.process_file(
                    source=effective_source,
                    output_root=self.output_dir,
                    relative_source=item.relative_path,
                    asset_type=item.asset_type,
                    dry_run=False,
                )
                metadata_entry = _lookup_metadata(
                    self.sources_metadata,
                    processed.source_relative_file,
                    processed.relative_file,
                )
                prepared_assets.append(
                    PreparedDropAsset(
                        processed=processed,
                        sfx_category=item.sfx_category,
                        env_category=item.env_category,
                        metadata_entry=metadata_entry,
                    )
                )

        summary = self.merger.merge(prepared_assets)
        return MergeSummary(
            manifest_path=summary.manifest_path,
            added_ids=summary.added_ids,
            updated_ids=summary.updated_ids,
            skipped_files=[*pre_skipped, *summary.skipped_files],
            added_environment_ids=summary.added_environment_ids,
            dry_run=False,
        )


def parse_args() -> argparse.Namespace:
    """Interpreta os argumentos CLI do utilitário de ingestão incremental."""
    parser = argparse.ArgumentParser(
        description=(
            "Ingere novos packs de áudio de uma pasta inbox/, normaliza via "
            "prepare_audio.py e mescla incrementalmente no library.yaml."
        )
    )
    parser.add_argument(
        "--inbox",
        "-i",
        type=Path,
        default=DEFAULT_INBOX_DIR,
        help="Pasta de entrada organizada por subpastas (padrão: C:\\Audio\\warden-kit-m0\\inbox).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Pasta de saída contendo library.yaml (padrão: C:\\Audio\\warden-kit-m0\\processed).",
    )
    parser.add_argument(
        "--type",
        default="sfx",
        choices=["music", "ambience", "variant", "element", "layer", "sfx", "stinger"],
        help="Tipo padrão caso não possa ser inferido pela subpasta.",
    )
    parser.add_argument(
        "--source",
        choices=sorted(SOURCE_PRESETS),
        default=None,
        help="Preenche créditos padrão para a fonte informada.",
    )
    parser.add_argument("--author", default=None, help="Sobrescreve autor nos créditos.")
    parser.add_argument("--license", default=None, help="Sobrescreve licença nos créditos.")
    parser.add_argument(
        "--source-url",
        default=None,
        help="Sobrescreve URL da fonte nos créditos.",
    )
    parser.add_argument(
        "--license-url",
        default=None,
        help="Sobrescreve URL da licença nos créditos.",
    )
    parser.add_argument(
        "--sources-metadata",
        type=Path,
        default=None,
        help="Sidecar JSON opcional com créditos por arquivo (autodetectado em --inbox).",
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
        default=DEFAULT_LOOP_CROSSFADE_SEC,
        help="Duração em segundos do tail-to-head crossfade para loops contínuos (padrão: 2.0).",
    )
    parser.add_argument(
        "--max-loop-duration",
        type=float,
        default=DEFAULT_MAX_LOOP_DURATION_SEC,
        help="Duração máxima em segundos para loops contínuos; 0 desativa a poda (padrão: 90.0).",
    )
    parser.add_argument(
        "--overwrite-existing",
        action="store_true",
        help="Reprocessa arquivos já catalogados (atualiza apenas duração e LUFS).",
    )
    parser.add_argument(
        "--register-environments",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Cria entrada básica em `environments` para novos assets `ambience` (padrão: ativo).",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Dispara POST /api/library/reload ao concluir a mesclagem.",
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help="URL base do servidor Warden Desk para reload (padrão: http://127.0.0.1:8420).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula varredura e mesclagem sem executar FFmpeg nem alterar library.yaml.",
    )
    return parser.parse_args()


def main() -> None:
    """Ponto de entrada CLI do importador incremental."""
    args = parse_args()
    if not args.inbox.exists():
        print(f"Pasta inbox não encontrada: {args.inbox}")
        return

    credit_options = CreditOptions(
        source=args.source,
        author=args.author,
        license=args.license,
        source_url=args.source_url,
        license_url=args.license_url,
    )
    importer = DropImporter(
        inbox_dir=args.inbox,
        output_dir=args.output,
        credit_options=credit_options,
        default_type=args.type,
        music_lufs=args.music_lufs,
        sfx_lufs=args.sfx_lufs,
        trim_silence=args.trim_silence,
        loop_crossfade=args.loop_crossfade,
        max_loop_duration=args.max_loop_duration,
        overwrite_existing=args.overwrite_existing,
        register_environments=args.register_environments,
        sources_metadata_path=args.sources_metadata,
    )
    summary = importer.run(dry_run=args.dry_run)
    prefix = "[DRY-RUN]" if summary.dry_run else "[OK]"
    print(
        f"{prefix} Manifesto: {summary.manifest_path} | "
        f"adicionados={len(summary.added_ids)} | "
        f"atualizados={len(summary.updated_ids)} | "
        f"ignorados={len(summary.skipped_files)} | "
        f"novos_ambientes={len(summary.added_environment_ids)}"
    )
    if summary.added_ids:
        print(f"  + Assets: {', '.join(summary.added_ids)}")
    if summary.added_environment_ids:
        print(f"  + Ambientes: {', '.join(summary.added_environment_ids)}")
    if summary.skipped_files:
        print(f"  = Ignorados: {', '.join(summary.skipped_files)}")

    if args.reload and not args.dry_run:
        reload_result = trigger_library_reload(args.api_url)
        status_label = "[RELOAD OK]" if reload_result.ok else "[RELOAD AVISO]"
        print(f"{status_label} {reload_result.message}")


if __name__ == "__main__":
    main()
