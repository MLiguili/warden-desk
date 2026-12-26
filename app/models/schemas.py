"""Schemas Pydantic (DTOs) e envelope padrão de erros da API REST (api-contract.md)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, NoReturn

from fastapi import HTTPException
from pydantic import BaseModel, Field

AssetType = Literal["music", "ambience", "variant", "element", "layer", "sfx", "stinger"]
VariantKey = Literal["normal", "emergency", "no_power"]
EnvironmentCategory = Literal["ship", "station", "surface", "custom"]
FavoriteTargetType = Literal["environment", "sfx"]
NoteCategory = Literal["session", "location", "npc", "clue", "general"]


def raise_api_error(status_code: int, code: str, message: str) -> NoReturn:
    """Lança HTTPException no envelope padrão `{detail: {code, message}}`."""
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message},
    )


class HealthResponse(BaseModel):
    """Resposta do endpoint `/api/health` com status do servidor, áudio e banco."""

    status: str
    app: str
    version: str
    audio_dir_exists: bool
    audio_dir_ok: bool
    db_ok: bool


class PublicConfigResponse(BaseModel):
    """Configurações seguras e editáveis expostas ao front-end."""

    crossfade_seconds: float
    combat_crossfade_seconds: float
    stinger_duck_enabled: bool
    audio_dir_configured: bool
    audio_dir_display: str


class ConfigPatchRequest(BaseModel):
    """Payload de atualização das preferências de reprodução via modal T7."""

    crossfade_seconds: float | None = Field(default=None, ge=2.0, le=4.0)
    combat_crossfade_seconds: float | None = Field(default=None, ge=0.2, le=1.5)
    stinger_duck_enabled: bool | None = None


class CreditInfo(BaseModel):
    """Metadados de atribuição e licença TASL CC-BY 4.0 (E3 / briefing §2.2)."""

    author: str
    source_url: str
    license: str
    license_url: str | None = None
    modified: bool = False
    modification_note: str | None = None


class AudioAssetDTO(BaseModel):
    """Representação pública de um arquivo de áudio do catálogo."""

    id: str
    title: str
    type: AssetType
    zone_id: str | None = None
    category: str | None = None
    tags: list[str] = Field(default_factory=list)
    duration_sec: float | None = None
    loudness_lufs: float | None = None
    gain_db: float = 0.0
    loop_start: float | None = None
    loop_end: float | None = None
    is_stinger: bool = False
    duck_music: bool = False
    is_favorite: bool = False
    available: bool = True
    media_url: str
    credit: CreditInfo


class MoodZoneDTO(BaseModel):
    """Zona da Roda de Mood (ou Modo Combate)."""

    id: str
    name: str
    position: Literal["ring", "center", "combat"]
    order: int
    accent_token: str
    track_ids: list[str] = Field(default_factory=list)
    track_count: int = 0


class EnvironmentElementDTO(BaseModel):
    """Elemento contextual ligado a um ambiente (máximo 5)."""

    id: str
    name: str
    icon: str | None = None
    asset_id: str
    default_gain: float = Field(default=0.7, ge=0.0, le=1.0)
    available: bool = True


class EnvironmentDTO(BaseModel):
    """Paisagem sonora base com variantes e elementos."""

    id: str
    name: str
    category: EnvironmentCategory
    icon: str | None = None
    tags: list[str] = Field(default_factory=list)
    is_favorite: bool = False
    is_custom: bool = False
    variants: dict[VariantKey, str]
    elements: list[EnvironmentElementDTO] = Field(default_factory=list, max_length=5)


class CustomEnvironmentElementInput(BaseModel):
    """Elemento contextual informado ao criar/editar um ambiente personalizado."""

    id: str | None = Field(default=None, max_length=80)
    name: str = Field(min_length=1, max_length=60)
    icon: str | None = Field(default=None, max_length=40)
    asset_id: str = Field(min_length=1, max_length=120)
    default_gain: float = Field(default=0.7, ge=0.0, le=1.0)


class CustomEnvironmentUpsertRequest(BaseModel):
    """Payload de criação/atualização de ambiente personalizado (Issue #15)."""

    id: str | None = Field(default=None, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    category: EnvironmentCategory = "custom"
    icon: str | None = Field(default=None, max_length=40)
    tags: list[str] = Field(default_factory=list)
    variants: dict[VariantKey, str]
    elements: list[CustomEnvironmentElementInput] = Field(default_factory=list, max_length=5)


class LayerSlotDTO(BaseModel):
    """Slot de camada livre (1..4)."""

    slot: int = Field(ge=1, le=4)
    asset_id: str
    volume: float = Field(default=0.7, ge=0.0, le=1.0)
    enabled: bool = True


class MixerVolumesDTO(BaseModel):
    """Volumes dos 3 canais + Master."""

    master: float = Field(default=0.85, ge=0.0, le=1.0)
    music: float = Field(default=0.75, ge=0.0, le=1.0)
    ambience: float = Field(default=0.75, ge=0.0, le=1.0)
    sfx: float = Field(default=0.85, ge=0.0, le=1.0)


class ValidationIssueDTO(BaseModel):
    """Diagnóstico individual da validação do catálogo (E4)."""

    severity: Literal["error", "warning"]
    code: str
    asset_id: str | None = None
    file: str | None = None
    message: str


class ValidationReportDTO(BaseModel):
    """Relatório consolidado da validação da biblioteca de áudio."""

    manifest_found: bool
    audio_dir_exists: bool
    total_assets: int
    available_count: int
    errors: list[ValidationIssueDTO] = Field(default_factory=list)
    warnings: list[ValidationIssueDTO] = Field(default_factory=list)
    orphan_files: list[str] = Field(default_factory=list)


class LibraryResponseDTO(BaseModel):
    """Catálogo consolidado consumido no boot pelo front-end."""

    zones: list[MoodZoneDTO]
    environments: list[EnvironmentDTO]
    assets: list[AudioAssetDTO]
    layers: list[AudioAssetDTO]
    sfx: list[AudioAssetDTO]
    stingers: list[AudioAssetDTO]
    validation: ValidationReportDTO


class CreditEntryDTO(BaseModel):
    """Linha consolidada para exibição e exportação de créditos TASL."""

    asset_id: str
    title: str
    type: AssetType
    file: str
    available: bool
    credit: CreditInfo


class CreditsResponseDTO(BaseModel):
    """Resposta do endpoint `/api/library/credits`."""

    total: int
    items: list[CreditEntryDTO]
    markdown: str


class FavoriteUpdateRequest(BaseModel):
    """Payload de marcação/desmarcação de favorito."""

    is_favorite: bool


class FavoriteResponse(BaseModel):
    """Resposta da operação de favorito."""

    target_type: FavoriteTargetType
    target_id: str
    is_favorite: bool


class ClientLogRequest(BaseModel):
    """Payload de registro de erro/evento do front-end para `data/warden_desk.log`."""

    level: Literal["error", "warn", "info"] = "error"
    source: str = Field(default="window", max_length=64)
    message: str = Field(min_length=1, max_length=1000)
    stack: str | None = Field(default=None, max_length=4000)
    url: str | None = Field(default=None, max_length=300)


class ClientLogResponse(BaseModel):
    """Confirmação de recebimento de log do navegador."""

    accepted: bool = True


class SessionStateDTO(BaseModel):
    """Snapshot do estado desejado da sessão (ADR-006 / NF6)."""

    version: int = 1
    active_campaign_id: str | None = None
    active_preset_id: str | None = None
    is_preset_modified: bool = False
    mood_zone_id: str = "silence"
    previous_mood_zone_id: str | None = None
    combat_mode: bool = False
    environment_id: str | None = None
    variant_key: VariantKey = "normal"
    intensity: float = Field(default=0.75, ge=0.0, le=1.0)
    active_element_ids: list[str] = Field(default_factory=list)
    active_layers: list[LayerSlotDTO] = Field(default_factory=list, max_length=4)
    volumes: MixerVolumesDTO = Field(default_factory=MixerVolumesDTO)
    stinger_asset_id: str | None = None
    is_paused: bool = False
    is_panic_muted: bool = False
    fallback_notes: list[str] = Field(default_factory=list)
    updated_at: datetime


class SessionStatePutRequest(BaseModel):
    """Payload completo para substituir o snapshot da sessão (`PUT /api/session-state`)."""

    active_campaign_id: str | None = None
    active_preset_id: str | None = None
    is_preset_modified: bool = False
    mood_zone_id: str = "silence"
    previous_mood_zone_id: str | None = None
    combat_mode: bool = False
    environment_id: str | None = None
    variant_key: VariantKey = "normal"
    intensity: float = Field(default=0.75, ge=0.0, le=1.0)
    active_element_ids: list[str] = Field(default_factory=list)
    active_layers: list[LayerSlotDTO] = Field(default_factory=list, max_length=4)
    volumes: MixerVolumesDTO = Field(default_factory=MixerVolumesDTO)
    stinger_asset_id: str | None = None
    is_paused: bool = False
    is_panic_muted: bool = False


class SessionStatePatchRequest(BaseModel):
    """Payload parcial para atualizar campos pontuais da sessão (`PATCH`)."""

    active_campaign_id: str | None = None
    active_preset_id: str | None = None
    is_preset_modified: bool | None = None
    mood_zone_id: str | None = None
    previous_mood_zone_id: str | None = None
    combat_mode: bool | None = None
    environment_id: str | None = None
    variant_key: VariantKey | None = None
    intensity: float | None = Field(default=None, ge=0.0, le=1.0)
    active_element_ids: list[str] | None = None
    active_layers: list[LayerSlotDTO] | None = Field(default=None, max_length=4)
    volumes: MixerVolumesDTO | None = None
    stinger_asset_id: str | None = None
    is_paused: bool | None = None
    is_panic_muted: bool | None = None


class ScenePresetCreate(BaseModel):
    """Payload de criação de Preset de Cena."""

    campaign_id: str | None = None
    name: str = Field(min_length=1, max_length=80)
    mood_zone_id: str = "silence"
    combat_mode: bool = False
    environment_id: str | None = None
    variant_key: VariantKey = "normal"
    intensity: float = Field(default=0.75, ge=0.0, le=1.0)
    active_element_ids: list[str] = Field(default_factory=list)
    active_layers: list[LayerSlotDTO] = Field(default_factory=list, max_length=4)
    volumes: MixerVolumesDTO = Field(default_factory=MixerVolumesDTO)
    stinger_asset_id: str | None = None
    scene_objective: str = ""
    scene_threat_clock: str = ""


class ScenePresetUpdate(BaseModel):
    """Payload de atualização parcial/completa de um Preset de Cena."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    mood_zone_id: str | None = None
    combat_mode: bool | None = None
    environment_id: str | None = None
    variant_key: VariantKey | None = None
    intensity: float | None = Field(default=None, ge=0.0, le=1.0)
    active_element_ids: list[str] | None = None
    active_layers: list[LayerSlotDTO] | None = Field(default=None, max_length=4)
    volumes: MixerVolumesDTO | None = None
    stinger_asset_id: str | None = None
    scene_objective: str | None = None
    scene_threat_clock: str | None = None


class ScenePresetDTO(BaseModel):
    """Representação serializada de um Preset de Cena."""

    id: str
    campaign_id: str
    name: str
    sort_order: int
    mood_zone_id: str
    combat_mode: bool
    environment_id: str | None
    variant_key: VariantKey
    intensity: float
    active_element_ids: list[str]
    active_layers: list[LayerSlotDTO]
    volumes: MixerVolumesDTO
    stinger_asset_id: str | None
    scene_objective: str
    scene_threat_clock: str
    created_at: datetime
    updated_at: datetime


class PresetReorderRequest(BaseModel):
    """Lista ordenada de IDs de preset para persistir reordenação de abas."""

    ordered_ids: list[str] = Field(min_length=1)


class CampaignCreate(BaseModel):
    """Payload de criação de campanha."""

    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    is_active: bool = True


class CampaignPatch(BaseModel):
    """Payload de atualização de campanha."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    is_active: bool | None = None


class CampaignDTO(BaseModel):
    """Representação pública de campanha."""

    id: str
    name: str
    description: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CrewMemberCreate(BaseModel):
    """Payload de criação de tripulante (DP9: Stress mínimo 2)."""

    campaign_id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    role_class: str = Field(default="", max_length=80)
    health: int = Field(default=10, ge=0)
    health_max: int = Field(default=10, ge=1)
    wounds: int = Field(default=0, ge=0)
    wounds_max: int = Field(default=2, ge=1)
    stress: int = Field(default=2, ge=2)
    conditions: list[str] = Field(default_factory=list)
    last_panic_result: str = ""


class CrewMemberPatch(BaseModel):
    """Payload de atualização rápida inline de tripulante."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    role_class: str | None = Field(default=None, max_length=80)
    health: int | None = Field(default=None, ge=0)
    health_max: int | None = Field(default=None, ge=1)
    wounds: int | None = Field(default=None, ge=0)
    wounds_max: int | None = Field(default=None, ge=1)
    stress: int | None = Field(default=None, ge=2)
    conditions: list[str] | None = None
    last_panic_result: str | None = None
    sort_order: int | None = None


class CrewMemberDTO(BaseModel):
    """Representação pública de tripulante."""

    id: str
    campaign_id: str
    name: str
    role_class: str
    health: int
    health_max: int
    wounds: int
    wounds_max: int
    stress: int
    conditions: list[str]
    last_panic_result: str
    sort_order: int
    updated_at: datetime


class CreatureCreate(BaseModel):
    """Payload de criação de criatura no Bestiário."""

    name: str = Field(min_length=1, max_length=120)
    creature_type: str = Field(default="", max_length=80)
    combat: int = 0
    instinct: int = 0
    health_max: int = Field(default=10, ge=1)
    wounds_max: int = Field(default=1, ge=1)
    damage: str = ""
    tactical_behavior: str = ""
    notes: str = ""


class CreatureUpdate(BaseModel):
    """Payload de atualização de criatura no Bestiário."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    creature_type: str | None = Field(default=None, max_length=80)
    combat: int | None = None
    instinct: int | None = None
    health_max: int | None = Field(default=None, ge=1)
    wounds_max: int | None = Field(default=None, ge=1)
    damage: str | None = None
    tactical_behavior: str | None = None
    notes: str | None = None


class CreatureDTO(BaseModel):
    """Representação pública de criatura do Bestiário."""

    id: str
    name: str
    creature_type: str
    combat: int
    instinct: int
    health_max: int
    wounds_max: int
    damage: str
    tactical_behavior: str
    notes: str
    updated_at: datetime


class SessionNoteCreate(BaseModel):
    """Payload de criação de nota de sessão (Issue #19)."""

    campaign_id: str | None = None
    title: str = Field(default="Sessão Atual", min_length=1, max_length=120)
    content: str = ""
    category: NoteCategory = "session"
    preset_id: str | None = Field(default=None, max_length=64)
    is_current: bool = True


class SessionNoteUpdate(BaseModel):
    """Payload de autosave e organização de nota de sessão (Issue #19)."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = None
    category: NoteCategory | None = None
    preset_id: str | None = Field(default=None, max_length=64)
    is_current: bool | None = None


class SessionNoteDTO(BaseModel):
    """Representação pública de nota de sessão."""

    id: str
    campaign_id: str
    title: str
    content: str
    category: NoteCategory = "session"
    preset_id: str | None = None
    is_current: bool
    created_at: datetime
    updated_at: datetime


def json_loads_list(raw: str) -> list[Any]:
    """Deserializa JSON armazenado como texto no SQLite com fallback para lista vazia."""
    import json

    try:
        parsed = json.loads(raw or "[]")
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []
