"""Modelos relacionais SQLModel persistidos em SQLite (ADR-002 / data-model.md)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    """Retorna o timestamp UTC atual compatível com SQLite."""
    return datetime.now(UTC)


def new_uuid() -> str:
    """Gera um identificador UUID v4 em string."""
    return str(uuid4())


class SchemaMeta(SQLModel, table=True):
    """Controle leve de versão do schema SQLite."""

    __tablename__ = "schema_meta"

    version: int = Field(primary_key=True)
    applied_at: datetime = Field(default_factory=utc_now)


class AppPreferences(SQLModel, table=True):
    """Preferências globais editáveis via modal T7 (`GET`/`PATCH /api/config`)."""

    __tablename__ = "app_preferences"

    id: int = Field(default=1, primary_key=True)
    crossfade_seconds: float = Field(default=3.0, ge=2.0, le=4.0)
    combat_crossfade_seconds: float = Field(default=1.2, ge=0.2, le=1.5)
    stinger_duck_enabled: bool = Field(default=True)
    updated_at: datetime = Field(default_factory=utc_now)


class Campaign(SQLModel, table=True):
    """Campanha ativa que agrupa presets, tripulação e notas de sessão."""

    __tablename__ = "campaigns"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    name: str = Field(max_length=120)
    description: str = Field(default="")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Favorite(SQLModel, table=True):
    """Preferência de favorito para ambientes ou SFX (chave composta)."""

    __tablename__ = "favorites"

    target_type: str = Field(primary_key=True, max_length=20)
    target_id: str = Field(primary_key=True, max_length=120)
    created_at: datetime = Field(default_factory=utc_now)


class ScenePreset(SQLModel, table=True):
    """Snapshot salvo de cena (áudio + objetivo/ameaça) aplicável em 1 clique."""

    __tablename__ = "scene_presets"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    campaign_id: str = Field(foreign_key="campaigns.id", ondelete="CASCADE", index=True)
    name: str = Field(max_length=80)
    sort_order: int = Field(default=0)
    mood_zone_id: str = Field(default="silence")
    combat_mode: bool = Field(default=False)
    environment_id: str | None = Field(default=None)
    variant_key: str = Field(default="normal")
    intensity: float = Field(default=0.75)
    active_element_ids_json: str = Field(default="[]")
    active_layers_json: str = Field(default="[]")
    vol_master: float = Field(default=0.85)
    vol_music: float = Field(default=0.75)
    vol_ambience: float = Field(default=0.75)
    vol_sfx: float = Field(default=0.85)
    stinger_asset_id: str | None = Field(default=None)
    scene_objective: str = Field(default="")
    scene_threat_clock: str = Field(default="")
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class SessionStateRecord(SQLModel, table=True):
    """Registro singleton (`id=1`) do estado desejado da sessão (ADR-006)."""

    __tablename__ = "session_state"

    id: int = Field(default=1, primary_key=True)
    version: int = Field(default=1)
    active_campaign_id: str | None = Field(
        default=None,
        foreign_key="campaigns.id",
        ondelete="SET NULL",
    )
    active_preset_id: str | None = Field(
        default=None,
        foreign_key="scene_presets.id",
        ondelete="SET NULL",
    )
    is_preset_modified: bool = Field(default=False)
    mood_zone_id: str = Field(default="silence")
    previous_mood_zone_id: str | None = Field(default=None)
    combat_mode: bool = Field(default=False)
    environment_id: str | None = Field(default=None)
    variant_key: str = Field(default="normal")
    intensity: float = Field(default=0.75)
    active_element_ids_json: str = Field(default="[]")
    active_layers_json: str = Field(default="[]")
    vol_master: float = Field(default=0.85)
    vol_music: float = Field(default=0.75)
    vol_ambience: float = Field(default=0.75)
    vol_sfx: float = Field(default=0.85)
    stinger_asset_id: str | None = Field(default=None)
    is_paused: bool = Field(default=False)
    is_panic_muted: bool = Field(default=False)
    updated_at: datetime = Field(default_factory=utc_now)


class CrewMember(SQLModel, table=True):
    """Ficha enxuta de tripulante (DP9: Health/Wounds/Stress >= 2/Condições/Pânico)."""

    __tablename__ = "crew_members"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    campaign_id: str = Field(foreign_key="campaigns.id", ondelete="CASCADE", index=True)
    name: str = Field(max_length=120)
    role_class: str = Field(default="", max_length=80)
    health: int = Field(default=10, ge=0)
    health_max: int = Field(default=10, ge=1)
    wounds: int = Field(default=0, ge=0)
    wounds_max: int = Field(default=2, ge=1)
    stress: int = Field(default=2, ge=2)
    conditions_json: str = Field(default="[]")
    last_panic_result: str = Field(default="")
    sort_order: int = Field(default=0)
    updated_at: datetime = Field(default_factory=utc_now)


class Creature(SQLModel, table=True):
    """Criatura cadastrada pelo Warden no Bestiário global (nasce vazio por padrão)."""

    __tablename__ = "creatures"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    name: str = Field(max_length=120, index=True)
    creature_type: str = Field(default="", max_length=80)
    combat: int = Field(default=0)
    instinct: int = Field(default=0)
    health_max: int = Field(default=10, ge=1)
    wounds_max: int = Field(default=1, ge=1)
    damage: str = Field(default="")
    tactical_behavior: str = Field(default="")
    notes: str = Field(default="")
    updated_at: datetime = Field(default_factory=utc_now)


class SessionNote(SQLModel, table=True):
    """Notas livres de sessão da campanha com autosave, categoria e vínculo opcional (F1 / #19)."""

    __tablename__ = "session_notes"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    campaign_id: str = Field(foreign_key="campaigns.id", ondelete="CASCADE", index=True)
    title: str = Field(max_length=120)
    content: str = Field(default="")
    category: str = Field(default="session", max_length=24)
    preset_id: str | None = Field(default=None, max_length=64)
    is_current: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class CustomEnvironment(SQLModel, table=True):
    """Ambiente sonoro personalizado criado pelo Warden e persistido no SQLite (Issue #15)."""

    __tablename__ = "custom_environments"

    id: str = Field(primary_key=True, max_length=120)
    name: str = Field(max_length=80)
    category: str = Field(default="custom", max_length=24)
    icon: str | None = Field(default=None, max_length=40)
    tags_json: str = Field(default="[]")
    variants_json: str = Field(default="{}")
    elements_json: str = Field(default="[]")
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
