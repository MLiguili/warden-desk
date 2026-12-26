"""Serviço de carregamento e validação do catálogo declarativo `library.yaml` (ADR-005)."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.models.schemas import (
    AssetType,
    AudioAssetDTO,
    CreditEntryDTO,
    CreditInfo,
    CreditsResponseDTO,
    EnvironmentDTO,
    EnvironmentElementDTO,
    LibraryResponseDTO,
    MoodZoneDTO,
    ValidationIssueDTO,
    ValidationReportDTO,
    VariantKey,
)

ASSET_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SUPPORTED_AUDIO_EXTENSIONS = {".ogg", ".opus", ".wav", ".flac", ".mp3", ".m4a", ".aac"}
LOOP_ASSET_TYPES = {"ambience", "variant", "element", "layer"}
VALID_ENV_CATEGORIES = {"ship", "station", "surface", "custom"}
VALID_VARIANT_KEYS: tuple[VariantKey, ...] = ("normal", "emergency", "no_power")

DEFAULT_ZONES_DATA: list[dict[str, Any]] = [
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
class AssetRecord:
    """Registro interno de asset com caminho resolvido e flags de segurança."""

    dto: AudioAssetDTO
    relative_file: str
    resolved_path: Path | None
    path_traversal: bool = False


class CatalogService:
    """Carrega, valida e consulta o catálogo `library.yaml` em memória."""

    def __init__(self, audio_dir: Path) -> None:
        """Inicializa o serviço apontando para `WARDEN_AUDIO_DIR` e carrega o manifest."""
        self.audio_dir = audio_dir
        self._lock = threading.RLock()
        self._assets_by_id: dict[str, AssetRecord] = {}
        self._zones_base: list[dict[str, Any]] = list(DEFAULT_ZONES_DATA)
        self._environments_base: list[dict[str, Any]] = []
        self._validation_report = ValidationReportDTO(
            manifest_found=False,
            audio_dir_exists=False,
            total_assets=0,
            available_count=0,
        )
        self.reload()

    def reload(self) -> ValidationReportDTO:
        """Recarrega e revalida `library.yaml` a partir do disco sem reiniciar o app."""
        with self._lock:
            base_dir = self.audio_dir
            audio_dir_exists = base_dir.exists() and base_dir.is_dir()
            manifest_path = base_dir / "library.yaml"
            errors: list[ValidationIssueDTO] = []
            warnings: list[ValidationIssueDTO] = []

            if not audio_dir_exists:
                warnings.append(
                    ValidationIssueDTO(
                        severity="warning",
                        code="AUDIO_DIR_MISSING",
                        message=f"Pasta de áudio não encontrada: {base_dir}",
                    )
                )
            if not manifest_path.exists():
                warnings.append(
                    ValidationIssueDTO(
                        severity="warning",
                        code="MANIFEST_MISSING",
                        file="library.yaml",
                        message="Arquivo library.yaml não encontrado; operando em modo degradado.",
                    )
                )
                self._assets_by_id = {}
                self._zones_base = list(DEFAULT_ZONES_DATA)
                self._environments_base = []
                self._validation_report = ValidationReportDTO(
                    manifest_found=False,
                    audio_dir_exists=audio_dir_exists,
                    total_assets=0,
                    available_count=0,
                    errors=errors,
                    warnings=warnings,
                    orphan_files=self._scan_orphans(base_dir, set()) if audio_dir_exists else [],
                )
                return self._validation_report

            try:
                raw_data = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError as exc:
                errors.append(
                    ValidationIssueDTO(
                        severity="error",
                        code="INVALID_YAML",
                        file="library.yaml",
                        message=f"Erro ao interpretar library.yaml: {exc}",
                    )
                )
                self._assets_by_id = {}
                self._zones_base = list(DEFAULT_ZONES_DATA)
                self._environments_base = []
                self._validation_report = ValidationReportDTO(
                    manifest_found=True,
                    audio_dir_exists=audio_dir_exists,
                    total_assets=0,
                    available_count=0,
                    errors=errors,
                    warnings=warnings,
                    orphan_files=[],
                )
                return self._validation_report

            zones_raw = raw_data.get("zones") or DEFAULT_ZONES_DATA
            self._zones_base = self._normalize_zones(zones_raw)

            base_resolved = base_dir.resolve()
            assets_by_id: dict[str, AssetRecord] = {}
            referenced_rel_paths: set[str] = set()

            for raw_asset in raw_data.get("assets") or []:
                if not isinstance(raw_asset, dict):
                    continue
                record = self._parse_and_validate_asset(
                    raw_asset=raw_asset,
                    base_dir=base_dir,
                    base_resolved=base_resolved,
                    audio_dir_exists=audio_dir_exists,
                    errors=errors,
                    warnings=warnings,
                )
                if record is None:
                    continue
                assets_by_id[record.dto.id] = record
                if record.resolved_path is not None and not record.path_traversal:
                    try:
                        rel_norm = record.resolved_path.relative_to(base_resolved).as_posix()
                        referenced_rel_paths.add(rel_norm.lower())
                    except ValueError:
                        pass

            self._assets_by_id = assets_by_id
            raw_envs = raw_data.get("environments") or []
            self._environments_base = (
                raw_envs if raw_envs else self._synthesize_default_environments(assets_by_id)
            )

            orphan_files = (
                self._scan_orphans(base_dir, referenced_rel_paths) if audio_dir_exists else []
            )
            for orphan in orphan_files:
                warnings.append(
                    ValidationIssueDTO(
                        severity="warning",
                        code="ORPHAN_FILE",
                        file=orphan,
                        message=f"Arquivo no disco sem referência em library.yaml: {orphan}",
                    )
                )

            available_count = sum(1 for item in assets_by_id.values() if item.dto.available)
            self._validation_report = ValidationReportDTO(
                manifest_found=True,
                audio_dir_exists=audio_dir_exists,
                total_assets=len(assets_by_id),
                available_count=available_count,
                errors=errors,
                warnings=warnings,
                orphan_files=orphan_files,
            )
            return self._validation_report

    @staticmethod
    def _normalize_zones(zones_raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Garante presença e ordenação das 10 zonas padrão do PRD §4.1."""
        by_id: dict[str, dict[str, Any]] = {item["id"]: dict(item) for item in DEFAULT_ZONES_DATA}
        for zone in zones_raw:
            if isinstance(zone, dict) and zone.get("id"):
                zid = str(zone["id"])
                merged = dict(by_id.get(zid, {}))
                merged.update(zone)
                by_id[zid] = merged
        return sorted(by_id.values(), key=lambda z: int(z.get("order", 0)))

    @staticmethod
    def _parse_and_validate_asset(
        raw_asset: dict[str, Any],
        base_dir: Path,
        base_resolved: Path,
        audio_dir_exists: bool,
        errors: list[ValidationIssueDTO],
        warnings: list[ValidationIssueDTO],
    ) -> AssetRecord | None:
        """Valida segurança de caminho, existência física, extensão e créditos TASL."""
        asset_id = str(raw_asset.get("id") or "").strip()
        if not asset_id or not ASSET_ID_PATTERN.match(asset_id):
            errors.append(
                ValidationIssueDTO(
                    severity="error",
                    code="INVALID_ASSET_ID",
                    asset_id=asset_id or None,
                    file=str(raw_asset.get("file") or ""),
                    message=f"ID inválido para asset: '{asset_id}'.",
                )
            )
            return None

        rel_file = str(raw_asset.get("file") or "").strip()
        asset_type_raw = str(raw_asset.get("type") or "sfx").strip().lower()
        valid_types = {"music", "ambience", "variant", "element", "layer", "sfx", "stinger"}
        asset_type: AssetType = (  # type: ignore[assignment]
            asset_type_raw if asset_type_raw in valid_types else "sfx"
        )

        credit_raw = raw_asset.get("credit") or {}
        if not isinstance(credit_raw, dict):
            credit_raw = {}
        author = str(credit_raw.get("author") or "").strip()
        source_url = str(credit_raw.get("source_url") or "").strip()
        license_name = str(credit_raw.get("license") or "").strip()
        license_url_raw = credit_raw.get("license_url")
        license_url = str(license_url_raw).strip() if license_url_raw else None
        modified = bool(credit_raw.get("modified", False))
        mod_note_raw = credit_raw.get("modification_note")
        modification_note = str(mod_note_raw).strip() if mod_note_raw else None

        if (
            not author
            or not license_name
            or author.upper().startswith("TODO")
            or license_name.upper().startswith("TODO")
        ):
            warnings.append(
                ValidationIssueDTO(
                    severity="warning",
                    code="MISSING_CREDIT",
                    asset_id=asset_id,
                    file=rel_file or None,
                    message=f"Créditos TASL incompletos para '{asset_id}'.",
                )
            )

        path_traversal = False
        resolved_path: Path | None = None
        available = False

        rel_obj = Path(rel_file)
        if not rel_file:
            errors.append(
                ValidationIssueDTO(
                    severity="error",
                    code="MISSING_FILE",
                    asset_id=asset_id,
                    message=f"Asset '{asset_id}' não declara campo 'file'.",
                )
            )
        elif rel_obj.is_absolute() or ".." in rel_obj.parts:
            path_traversal = True
            errors.append(
                ValidationIssueDTO(
                    severity="error",
                    code="PATH_TRAVERSAL",
                    asset_id=asset_id,
                    file=rel_file,
                    message=f"Caminho fora da pasta de áudio bloqueado para '{asset_id}'.",
                )
            )
        else:
            candidate = (base_dir / rel_obj).resolve()
            if not candidate.is_relative_to(base_resolved):
                path_traversal = True
                errors.append(
                    ValidationIssueDTO(
                        severity="error",
                        code="PATH_TRAVERSAL",
                        asset_id=asset_id,
                        file=rel_file,
                        message=f"Symlink/caminho escapando da raiz bloqueado para '{asset_id}'.",
                    )
                )
            else:
                resolved_path = candidate
                if not audio_dir_exists or not candidate.exists() or not candidate.is_file():
                    errors.append(
                        ValidationIssueDTO(
                            severity="error",
                            code="MISSING_FILE",
                            asset_id=asset_id,
                            file=rel_file,
                            message=f"Arquivo ausente no disco para '{asset_id}': {rel_file}",
                        )
                    )
                elif candidate.stat().st_size == 0:
                    errors.append(
                        ValidationIssueDTO(
                            severity="error",
                            code="EMPTY_FILE",
                            asset_id=asset_id,
                            file=rel_file,
                            message=f"Arquivo vazio (0 bytes) para '{asset_id}': {rel_file}",
                        )
                    )
                else:
                    available = True
                    ext = candidate.suffix.lower()
                    if ext not in SUPPORTED_AUDIO_EXTENSIONS:
                        warnings.append(
                            ValidationIssueDTO(
                                severity="warning",
                                code="UNSUPPORTED_EXTENSION",
                                asset_id=asset_id,
                                file=rel_file,
                                message=f"Extensão incomum '{ext}' em '{asset_id}'.",
                            )
                        )
                    elif asset_type in LOOP_ASSET_TYPES and ext == ".mp3":
                        warnings.append(
                            ValidationIssueDTO(
                                severity="warning",
                                code="MP3_LOOP_RISK",
                                asset_id=asset_id,
                                file=rel_file,
                                message=(
                                    f"Loop '{asset_id}' em MP3 pode gerar clique na emenda; "
                                    "prefira OGG Opus."
                                ),
                            )
                        )

        gain_db_val = raw_asset.get("gain_db", 0.0)
        try:
            gain_db = float(gain_db_val) if gain_db_val is not None else 0.0
        except (TypeError, ValueError):
            gain_db = 0.0

        dto = AudioAssetDTO(
            id=asset_id,
            title=str(raw_asset.get("title") or asset_id),
            type=asset_type,
            zone_id=raw_asset.get("zone_id"),
            category=raw_asset.get("category"),
            tags=[str(tag) for tag in (raw_asset.get("tags") or [])],
            duration_sec=raw_asset.get("duration_sec"),
            loudness_lufs=raw_asset.get("loudness_lufs"),
            gain_db=gain_db,
            loop_start=raw_asset.get("loop_start"),
            loop_end=raw_asset.get("loop_end"),
            is_stinger=asset_type == "stinger",
            duck_music=bool(raw_asset.get("duck_music", asset_type == "stinger")),
            is_favorite=False,
            available=available,
            media_url=f"/api/media/{asset_id}",
            credit=CreditInfo(
                author=author or "Desconhecido",
                source_url=source_url,
                license=license_name or "Não informada",
                license_url=license_url,
                modified=modified,
                modification_note=modification_note,
            ),
        )
        return AssetRecord(
            dto=dto,
            relative_file=rel_file,
            resolved_path=resolved_path,
            path_traversal=path_traversal,
        )

    @staticmethod
    def _synthesize_default_environments(
        assets_by_id: dict[str, AssetRecord],
    ) -> list[dict[str, Any]]:
        """Sintetiza ambientes padrão caso `environments` venha vazio no `library.yaml`."""
        ambiences = [rec.dto for rec in assets_by_id.values() if rec.dto.type == "ambience"]
        if not ambiences:
            return []

        elements = [rec.dto for rec in assets_by_id.values() if rec.dto.type == "element"][:5]
        synthesized: list[dict[str, Any]] = []
        for idx, amb in enumerate(ambiences):
            env_id = amb.id.removeprefix("ambience_") or amb.id
            env_elements = (
                [
                    {
                        "id": elem.id,
                        "name": elem.title,
                        "asset_id": elem.id,
                        "default_gain": 0.7,
                    }
                    for elem in elements
                ]
                if idx == 0
                else []
            )
            synthesized.append(
                {
                    "id": env_id,
                    "name": amb.title,
                    "category": "ship",
                    "tags": list(amb.tags),
                    "variants": {"normal": amb.id},
                    "elements": env_elements,
                }
            )
        return synthesized

    @staticmethod
    def _scan_orphans(base_dir: Path, referenced_rel_paths: set[str]) -> list[str]:
        """Localiza arquivos de áudio no diretório não referenciados pelo `library.yaml`."""
        base_resolved = base_dir.resolve()
        orphans: list[str] = []
        for path in sorted(base_dir.rglob("*")):
            if path.is_file() and path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS:
                rel = path.resolve().relative_to(base_resolved).as_posix()
                if rel.lower() not in referenced_rel_paths:
                    orphans.append(rel)
        return orphans

    def get_asset_record(self, asset_id: str) -> AssetRecord | None:
        """Retorna o registro interno de um asset pelo ID (usado pelo `MediaService`)."""
        with self._lock:
            return self._assets_by_id.get(asset_id)

    def get_validation_report(self) -> ValidationReportDTO:
        """Retorna o relatório mais recente da validação da biblioteca (E4)."""
        with self._lock:
            return self._validation_report.model_copy(deep=True)

    def get_zones(self) -> list[MoodZoneDTO]:
        """Retorna as zonas de mood preenchidas apenas com faixas disponíveis."""
        with self._lock:
            tracks_by_zone: dict[str, list[str]] = {}
            for rec in self._assets_by_id.values():
                if rec.dto.type == "music" and rec.dto.available and rec.dto.zone_id:
                    tracks_by_zone.setdefault(rec.dto.zone_id, []).append(rec.dto.id)

            zones: list[MoodZoneDTO] = []
            for z in self._zones_base:
                zid = str(z["id"])
                track_ids = tracks_by_zone.get(zid, [])
                zones.append(
                    MoodZoneDTO(
                        id=zid,
                        name=str(z["name"]),
                        position=z["position"],
                        order=int(z["order"]),
                        accent_token=str(z.get("accent_token") or zid),
                        track_ids=track_ids,
                        track_count=len(track_ids),
                    )
                )
            return zones

    def get_assets(
        self,
        asset_type: str | None = None,
        zone_id: str | None = None,
        category: str | None = None,
        query: str | None = None,
        sfx_favorites: set[str] | None = None,
    ) -> list[AudioAssetDTO]:
        """Lista assets com filtros opcionais e marcador de favorito aplicado."""
        fav_set = sfx_favorites or set()
        q_lower = query.strip().lower() if query else None
        with self._lock:
            results: list[AudioAssetDTO] = []
            for rec in self._assets_by_id.values():
                dto = rec.dto
                if asset_type and dto.type != asset_type:
                    continue
                if zone_id and dto.zone_id != zone_id:
                    continue
                if category and dto.category != category:
                    continue
                if q_lower:
                    haystack = " ".join([dto.id, dto.title, *dto.tags]).lower()
                    if q_lower not in haystack:
                        continue
                is_fav = dto.id in fav_set if dto.type in {"sfx", "stinger"} else False
                results.append(dto.model_copy(update={"is_favorite": is_fav}))
            return results

    def has_manifest_environment(self, env_id: str) -> bool:
        """Indica se um ID de ambiente pertence ao manifesto somente leitura `library.yaml`."""
        with self._lock:
            return any(
                isinstance(raw, dict) and str(raw.get("id") or "") == env_id
                for raw in self._environments_base
            )

    def has_asset(self, asset_id: str) -> bool:
        """Verifica se um asset existe no catálogo carregado."""
        with self._lock:
            return asset_id in self._assets_by_id

    def is_asset_available(self, asset_id: str) -> bool:
        """Verifica se um asset existe e seu arquivo de áudio está acessível."""
        with self._lock:
            rec = self._assets_by_id.get(asset_id)
            return bool(rec and rec.dto.available)

    def get_environments(
        self,
        category: str | None = None,
        favorite: bool | None = None,
        query: str | None = None,
        env_favorites: set[str] | None = None,
        custom_environments: list[EnvironmentDTO] | None = None,
    ) -> list[EnvironmentDTO]:
        """Lista ambientes do `library.yaml` mesclados com ambientes personalizados."""
        fav_set = env_favorites or set()
        q_lower = query.strip().lower() if query else None
        with self._lock:
            merged: list[EnvironmentDTO] = []
            for raw_env in self._environments_base:
                if not isinstance(raw_env, dict) or not raw_env.get("id"):
                    continue
                env_id = str(raw_env["id"])
                env_cat = str(raw_env.get("category") or "custom").lower()
                if env_cat not in VALID_ENV_CATEGORIES:
                    env_cat = "custom"
                is_fav = env_id in fav_set

                variants_raw = raw_env.get("variants") or {}
                variants: dict[VariantKey, str] = {}
                for v_key in VALID_VARIANT_KEYS:
                    if v_key in variants_raw and variants_raw[v_key]:
                        variants[v_key] = str(variants_raw[v_key])

                elements: list[EnvironmentElementDTO] = []
                for raw_elem in (raw_env.get("elements") or [])[:5]:
                    if not isinstance(raw_elem, dict) or not raw_elem.get("asset_id"):
                        continue
                    elem_asset_id = str(raw_elem["asset_id"])
                    asset_rec = self._assets_by_id.get(elem_asset_id)
                    elements.append(
                        EnvironmentElementDTO(
                            id=str(raw_elem.get("id") or elem_asset_id),
                            name=str(raw_elem.get("name") or elem_asset_id),
                            icon=raw_elem.get("icon"),
                            asset_id=elem_asset_id,
                            default_gain=float(raw_elem.get("default_gain", 0.7)),
                            available=bool(asset_rec and asset_rec.dto.available),
                        )
                    )

                merged.append(
                    EnvironmentDTO(
                        id=env_id,
                        name=str(raw_env.get("name") or env_id),
                        category=env_cat,  # type: ignore[arg-type]
                        icon=raw_env.get("icon"),
                        tags=[str(tag) for tag in (raw_env.get("tags") or [])],
                        is_favorite=is_fav,
                        is_custom=False,
                        variants=variants,
                        elements=elements,
                    )
                )

            if custom_environments:
                existing_ids = {item.id for item in merged}
                for custom in custom_environments:
                    if custom.id in existing_ids:
                        continue
                    merged.append(
                        custom.model_copy(
                            update={
                                "is_custom": True,
                                "is_favorite": custom.id in fav_set,
                            }
                        )
                    )

            results: list[EnvironmentDTO] = []
            for dto in merged:
                if category and category != "all" and dto.category != category:
                    continue
                if favorite is True and not dto.is_favorite:
                    continue
                if favorite is False and dto.is_favorite:
                    continue
                if q_lower:
                    haystack = " ".join([dto.id, dto.name, *dto.tags]).lower()
                    if q_lower not in haystack:
                        continue
                results.append(dto)
            return results

    def get_sfx(
        self,
        category: str | None = None,
        favorite: bool | None = None,
        query: str | None = None,
        sfx_favorites: set[str] | None = None,
    ) -> list[AudioAssetDTO]:
        """Lista SFX e Stingers com filtros por categoria, favorito e busca."""
        all_sfx = self.get_assets(
            asset_type="sfx",
            category=category if category and category != "all" else None,
            query=query,
            sfx_favorites=sfx_favorites,
        ) + self.get_assets(
            asset_type="stinger",
            category=category if category and category != "all" else None,
            query=query,
            sfx_favorites=sfx_favorites,
        )
        if favorite is True:
            return [item for item in all_sfx if item.is_favorite]
        if favorite is False:
            return [item for item in all_sfx if not item.is_favorite]
        return all_sfx

    def get_library(
        self,
        env_favorites: set[str] | None = None,
        sfx_favorites: set[str] | None = None,
        custom_environments: list[EnvironmentDTO] | None = None,
    ) -> LibraryResponseDTO:
        """Retorna o catálogo consolidado completo para inicialização do cockpit."""
        assets = self.get_assets(sfx_favorites=sfx_favorites)
        layers = [item for item in assets if item.type == "layer"]
        sfx = [item for item in assets if item.type == "sfx"]
        stingers = [item for item in assets if item.type == "stinger"]
        return LibraryResponseDTO(
            zones=self.get_zones(),
            environments=self.get_environments(
                env_favorites=env_favorites,
                custom_environments=custom_environments,
            ),
            assets=assets,
            layers=layers,
            sfx=sfx,
            stingers=stingers,
            validation=self.get_validation_report(),
        )

    def get_credits(self) -> CreditsResponseDTO:
        """Gera a lista e o Markdown formatado em conformidade TASL CC-BY 4.0 (E3)."""
        with self._lock:
            items: list[CreditEntryDTO] = []
            lines = [
                "# Créditos de Áudio — Warden Desk",
                "",
                "| Título | Tipo | Autor | Licença | Fonte | Modificações |",
                "|---|---|---|---|---|---|",
            ]
            for rec in self._assets_by_id.values():
                dto = rec.dto
                items.append(
                    CreditEntryDTO(
                        asset_id=dto.id,
                        title=dto.title,
                        type=dto.type,
                        file=rec.relative_file,
                        available=dto.available,
                        credit=dto.credit,
                    )
                )
                lic_cell = (
                    f"[{dto.credit.license}]({dto.credit.license_url})"
                    if dto.credit.license_url
                    else dto.credit.license
                )
                src_cell = (
                    f"[Link]({dto.credit.source_url})"
                    if dto.credit.source_url.startswith("http")
                    else dto.credit.source_url or "—"
                )
                mod_cell = dto.credit.modification_note or ("Sim" if dto.credit.modified else "Não")
                lines.append(
                    f"| {dto.title} | {dto.type} | {dto.credit.author} | "
                    f"{lic_cell} | {src_cell} | {mod_cell} |"
                )

            return CreditsResponseDTO(
                total=len(items),
                items=items,
                markdown="\n".join(lines),
            )
