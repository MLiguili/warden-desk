"""Endpoints de CRUD, duplicação e reordenação de Presets de Cena (`/api/presets`)."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlmodel import Session, select

from app.db import get_session
from app.models.db_models import Campaign, ScenePreset, utc_now
from app.models.schemas import (
    LayerSlotDTO,
    MixerVolumesDTO,
    PresetReorderRequest,
    ScenePresetCreate,
    ScenePresetDTO,
    ScenePresetUpdate,
    json_loads_list,
    raise_api_error,
)

router = APIRouter(prefix="/api/presets", tags=["presets"])
SessionDep = Annotated[Session, Depends(get_session)]


def _resolve_campaign_id(session: Session, campaign_id: str | None) -> str:
    """Resolve a campanha informada ou retorna a campanha ativa padrão."""
    if campaign_id:
        camp = session.get(Campaign, campaign_id)
        if not camp:
            raise_api_error(404, "CAMPAIGN_NOT_FOUND", f"Campanha '{campaign_id}' não encontrada.")
        return camp.id
    active = session.exec(select(Campaign).where(Campaign.is_active == True)).first()  # noqa: E712
    if active:
        return active.id
    first = session.exec(select(Campaign)).first()
    if not first:
        raise_api_error(404, "CAMPAIGN_NOT_FOUND", "Nenhuma campanha cadastrada.")
    return first.id


def _preset_to_dto(row: ScenePreset) -> ScenePresetDTO:
    """Converte uma linha `ScenePreset` do SQLite para `ScenePresetDTO`."""
    layers_raw = json_loads_list(row.active_layers_json)
    layers = [LayerSlotDTO.model_validate(item) for item in layers_raw]
    return ScenePresetDTO(
        id=row.id,
        campaign_id=row.campaign_id,
        name=row.name,
        sort_order=row.sort_order,
        mood_zone_id=row.mood_zone_id,
        combat_mode=row.combat_mode,
        environment_id=row.environment_id,
        variant_key=row.variant_key,  # type: ignore[arg-type]
        intensity=row.intensity,
        active_element_ids=[str(x) for x in json_loads_list(row.active_element_ids_json)],
        active_layers=layers,
        volumes=MixerVolumesDTO(
            master=row.vol_master,
            music=row.vol_music,
            ambience=row.vol_ambience,
            sfx=row.vol_sfx,
        ),
        stinger_asset_id=row.stinger_asset_id,
        scene_objective=row.scene_objective,
        scene_threat_clock=row.scene_threat_clock,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("", response_model=list[ScenePresetDTO])
def list_presets(
    session: SessionDep,
    campaign_id: str | None = Query(default=None),
) -> list[ScenePresetDTO]:
    """Lista os presets de cena da campanha ordenados por `sort_order`."""
    target_campaign = _resolve_campaign_id(session, campaign_id)
    rows = session.exec(
        select(ScenePreset)
        .where(ScenePreset.campaign_id == target_campaign)
        .order_by(ScenePreset.sort_order, ScenePreset.created_at)
    ).all()
    return [_preset_to_dto(row) for row in rows]


@router.post("", response_model=ScenePresetDTO, status_code=status.HTTP_201_CREATED)
def create_preset(payload: ScenePresetCreate, session: SessionDep) -> ScenePresetDTO:
    """Cria um novo Preset de Cena ao final da ordem das abas."""
    campaign_id = _resolve_campaign_id(session, payload.campaign_id)
    existing = session.exec(select(ScenePreset).where(ScenePreset.campaign_id == campaign_id)).all()
    next_order = max((item.sort_order for item in existing), default=-1) + 1

    preset = ScenePreset(
        campaign_id=campaign_id,
        name=payload.name.strip(),
        sort_order=next_order,
        mood_zone_id=payload.mood_zone_id,
        combat_mode=payload.combat_mode,
        environment_id=payload.environment_id,
        variant_key=payload.variant_key,
        intensity=payload.intensity,
        active_element_ids_json=json.dumps(payload.active_element_ids),
        active_layers_json=json.dumps([layer.model_dump() for layer in payload.active_layers]),
        vol_master=payload.volumes.master,
        vol_music=payload.volumes.music,
        vol_ambience=payload.volumes.ambience,
        vol_sfx=payload.volumes.sfx,
        stinger_asset_id=payload.stinger_asset_id,
        scene_objective=payload.scene_objective,
        scene_threat_clock=payload.scene_threat_clock,
    )
    session.add(preset)
    session.commit()
    session.refresh(preset)
    return _preset_to_dto(preset)


@router.patch("/reorder", response_model=list[ScenePresetDTO])
def reorder_presets(payload: PresetReorderRequest, session: SessionDep) -> list[ScenePresetDTO]:
    """Reordena as abas de preset conforme a lista `ordered_ids`."""
    updated: list[ScenePreset] = []
    for idx, preset_id in enumerate(payload.ordered_ids):
        row = session.get(ScenePreset, preset_id)
        if not row:
            raise_api_error(404, "PRESET_NOT_FOUND", f"Preset '{preset_id}' não encontrado.")
        row.sort_order = idx
        row.updated_at = utc_now()
        session.add(row)
        updated.append(row)
    session.commit()
    for row in updated:
        session.refresh(row)
    return [_preset_to_dto(row) for row in updated]


@router.put("/{preset_id}", response_model=ScenePresetDTO)
def update_preset(
    preset_id: str,
    payload: ScenePresetUpdate,
    session: SessionDep,
) -> ScenePresetDTO:
    """Atualiza um Preset de Cena existente (renomear, sobrescrever mix ou texto de cena)."""
    row = session.get(ScenePreset, preset_id)
    if not row:
        raise_api_error(404, "PRESET_NOT_FOUND", f"Preset '{preset_id}' não encontrado.")

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        row.name = str(data["name"]).strip()
    if "mood_zone_id" in data and data["mood_zone_id"] is not None:
        row.mood_zone_id = data["mood_zone_id"]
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
    if "scene_objective" in data and data["scene_objective"] is not None:
        row.scene_objective = data["scene_objective"]
    if "scene_threat_clock" in data and data["scene_threat_clock"] is not None:
        row.scene_threat_clock = data["scene_threat_clock"]

    row.updated_at = utc_now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return _preset_to_dto(row)


@router.post(
    "/{preset_id}/duplicate", response_model=ScenePresetDTO, status_code=status.HTTP_201_CREATED
)
def duplicate_preset(preset_id: str, session: SessionDep) -> ScenePresetDTO:
    """Duplica um Preset de Cena preservando todas as configurações."""
    source = session.get(ScenePreset, preset_id)
    if not source:
        raise_api_error(404, "PRESET_NOT_FOUND", f"Preset '{preset_id}' não encontrado.")

    siblings = session.exec(
        select(ScenePreset).where(ScenePreset.campaign_id == source.campaign_id)
    ).all()
    next_order = max((item.sort_order for item in siblings), default=-1) + 1

    copy = ScenePreset(
        campaign_id=source.campaign_id,
        name=f"{source.name[:70]} (Cópia)",
        sort_order=next_order,
        mood_zone_id=source.mood_zone_id,
        combat_mode=source.combat_mode,
        environment_id=source.environment_id,
        variant_key=source.variant_key,
        intensity=source.intensity,
        active_element_ids_json=source.active_element_ids_json,
        active_layers_json=source.active_layers_json,
        vol_master=source.vol_master,
        vol_music=source.vol_music,
        vol_ambience=source.vol_ambience,
        vol_sfx=source.vol_sfx,
        stinger_asset_id=source.stinger_asset_id,
        scene_objective=source.scene_objective,
        scene_threat_clock=source.scene_threat_clock,
    )
    session.add(copy)
    session.commit()
    session.refresh(copy)
    return _preset_to_dto(copy)


@router.delete("/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preset(preset_id: str, session: SessionDep) -> None:
    """Remove um Preset de Cena pelo ID."""
    row = session.get(ScenePreset, preset_id)
    if not row:
        raise_api_error(404, "PRESET_NOT_FOUND", f"Preset '{preset_id}' não encontrado.")
    session.delete(row)
    session.commit()
