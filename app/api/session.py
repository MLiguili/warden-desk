"""Endpoints do snapshot de estado da sessão (`/api/session-state`) — ADR-006."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.models.db_models import SessionStateRecord, utc_now
from app.models.schemas import (
    LayerSlotDTO,
    MixerVolumesDTO,
    SessionStateDTO,
    SessionStatePatchRequest,
    SessionStatePutRequest,
    json_loads_list,
)

router = APIRouter(prefix="/api/session-state", tags=["session"])
SessionDep = Annotated[Session, Depends(get_session)]


def _get_or_create_state(session: Session) -> SessionStateRecord:
    """Obtém o registro singleton (`id=1`) de estado da sessão ou cria um padrão."""
    row = session.get(SessionStateRecord, 1)
    if not row:
        row = SessionStateRecord(id=1, version=1)
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def _state_to_dto(row: SessionStateRecord) -> SessionStateDTO:
    """Serializa `SessionStateRecord` para `SessionStateDTO`."""
    layers_raw = json_loads_list(row.active_layers_json)
    return SessionStateDTO(
        version=row.version,
        active_campaign_id=row.active_campaign_id,
        active_preset_id=row.active_preset_id,
        is_preset_modified=row.is_preset_modified,
        mood_zone_id=row.mood_zone_id,
        previous_mood_zone_id=row.previous_mood_zone_id,
        combat_mode=row.combat_mode,
        environment_id=row.environment_id,
        variant_key=row.variant_key,  # type: ignore[arg-type]
        intensity=row.intensity,
        active_element_ids=[str(x) for x in json_loads_list(row.active_element_ids_json)],
        active_layers=[LayerSlotDTO.model_validate(item) for item in layers_raw],
        volumes=MixerVolumesDTO(
            master=row.vol_master,
            music=row.vol_music,
            ambience=row.vol_ambience,
            sfx=row.vol_sfx,
        ),
        stinger_asset_id=row.stinger_asset_id,
        is_paused=row.is_paused,
        is_panic_muted=row.is_panic_muted,
        updated_at=row.updated_at,
    )


@router.get("", response_model=SessionStateDTO)
def get_session_state(session: SessionDep) -> SessionStateDTO:
    """Retorna o último snapshot persistido no SQLite para recuperação pós-F5 (NF6)."""
    return _state_to_dto(_get_or_create_state(session))


@router.put("", response_model=SessionStateDTO)
def put_session_state(
    payload: SessionStatePutRequest,
    session: SessionDep,
) -> SessionStateDTO:
    """Substitui o snapshot do estado da sessão incrementando `version`."""
    row = _get_or_create_state(session)
    row.active_campaign_id = payload.active_campaign_id or row.active_campaign_id
    row.active_preset_id = payload.active_preset_id
    row.is_preset_modified = payload.is_preset_modified
    row.mood_zone_id = payload.mood_zone_id
    row.previous_mood_zone_id = payload.previous_mood_zone_id
    row.combat_mode = payload.combat_mode
    row.environment_id = payload.environment_id
    row.variant_key = payload.variant_key
    row.intensity = payload.intensity
    row.active_element_ids_json = json.dumps(payload.active_element_ids)
    row.active_layers_json = json.dumps([layer.model_dump() for layer in payload.active_layers])
    row.vol_master = payload.volumes.master
    row.vol_music = payload.volumes.music
    row.vol_ambience = payload.volumes.ambience
    row.vol_sfx = payload.volumes.sfx
    row.stinger_asset_id = payload.stinger_asset_id
    row.is_paused = payload.is_paused
    row.is_panic_muted = payload.is_panic_muted
    row.version += 1
    row.updated_at = utc_now()

    session.add(row)
    session.commit()
    session.refresh(row)
    return _state_to_dto(row)


@router.patch("", response_model=SessionStateDTO)
def patch_session_state(
    payload: SessionStatePatchRequest,
    session: SessionDep,
) -> SessionStateDTO:
    """Atualiza parcialmente o snapshot do estado da sessão incrementando `version`."""
    row = _get_or_create_state(session)
    data = payload.model_dump(exclude_unset=True)

    if "active_campaign_id" in data:
        row.active_campaign_id = data["active_campaign_id"]
    if "active_preset_id" in data:
        row.active_preset_id = data["active_preset_id"]
    if "is_preset_modified" in data and data["is_preset_modified"] is not None:
        row.is_preset_modified = bool(data["is_preset_modified"])
    if "mood_zone_id" in data and data["mood_zone_id"] is not None:
        row.mood_zone_id = data["mood_zone_id"]
    if "previous_mood_zone_id" in data:
        row.previous_mood_zone_id = data["previous_mood_zone_id"]
    if "combat_mode" in data and data["combat_mode"] is not None:
        row.combat_mode = bool(data["combat_mode"])
    if "environment_id" in data:
        row.environment_id = data["environment_id"]
    if "variant_key" in data and data["variant_key"] is not None:
        row.variant_key = data["variant_key"]
    if "intensity" in data and data["intensity"] is not None:
        row.intensity = float(data["intensity"])
    if "active_element_ids" in data and data["active_element_ids"] is not None:
        row.active_element_ids_json = json.dumps(data["active_element_ids"])
    if "active_layers" in data and payload.active_layers is not None:
        row.active_layers_json = json.dumps([layer.model_dump() for layer in payload.active_layers])
    if "volumes" in data and payload.volumes is not None:
        row.vol_master = payload.volumes.master
        row.vol_music = payload.volumes.music
        row.vol_ambience = payload.volumes.ambience
        row.vol_sfx = payload.volumes.sfx
    if "stinger_asset_id" in data:
        row.stinger_asset_id = data["stinger_asset_id"]
    if "is_paused" in data and data["is_paused"] is not None:
        row.is_paused = bool(data["is_paused"])
    if "is_panic_muted" in data and data["is_panic_muted"] is not None:
        row.is_panic_muted = bool(data["is_panic_muted"])

    row.version += 1
    row.updated_at = utc_now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return _state_to_dto(row)
