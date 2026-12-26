"""Endpoints do snapshot de estado da sessão (`/api/session-state`) — ADR-006."""

from __future__ import annotations

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request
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
from app.services.catalog_service import CatalogService
from app.services.custom_env_service import load_custom_environments

router = APIRouter(prefix="/api/session-state", tags=["session"])
SessionDep = Annotated[Session, Depends(get_session)]


def _get_catalog(request: Request) -> CatalogService | None:
    """Obtém a instância do `CatalogService` registrada na aplicação."""
    return getattr(request.app.state, "catalog", None)


def _get_or_create_state(session: Session) -> SessionStateRecord:
    """Obtém o registro singleton (`id=1`) de estado da sessão ou cria um padrão."""
    row = session.get(SessionStateRecord, 1)
    if not row:
        row = SessionStateRecord(id=1, version=1)
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def _sanitize_session_state(
    row: SessionStateRecord,
    catalog: CatalogService | None,
    session: Session,
) -> list[str]:
    """Valida IDs salvos contra a biblioteca ativa e aplica fallback seguro (Issue #2)."""
    if catalog is None:
        return []

    notes: list[str] = []
    changed = False

    zones_by_id = {z.id: z for z in catalog.get_zones()}
    if row.mood_zone_id != "silence":
        z_meta = zones_by_id.get(row.mood_zone_id)
        if not z_meta or z_meta.track_count == 0:
            notes.append(f"Zona '{row.mood_zone_id}' indisponível: ajustada para 'silence'.")
            row.mood_zone_id = "silence"
            changed = True

    if row.previous_mood_zone_id and row.previous_mood_zone_id != "silence":
        prev_meta = zones_by_id.get(row.previous_mood_zone_id)
        if not prev_meta or prev_meta.track_count == 0:
            row.previous_mood_zone_id = None
            changed = True

    if row.combat_mode:
        combat_zone = zones_by_id.get("combat")
        if not combat_zone or combat_zone.track_count == 0:
            notes.append("Combate sem faixas na biblioteca atual: desativado.")
            row.combat_mode = False
            changed = True

    custom_envs = load_custom_environments(session, catalog)
    envs = catalog.get_environments(custom_environments=custom_envs)
    envs_by_id = {env.id: env for env in envs}
    resolved_env = envs_by_id.get(row.environment_id) if row.environment_id else None

    if row.environment_id and resolved_env is None:
        fallback_env = envs[0] if envs else None
        notes.append(
            f"Ambiente '{row.environment_id}' ausente na biblioteca: "
            f"substituído por '{fallback_env.id if fallback_env else 'nenhum'}'."
        )
        row.environment_id = fallback_env.id if fallback_env else None
        row.active_element_ids_json = "[]"
        resolved_env = fallback_env
        changed = True

    if resolved_env is not None:
        if row.variant_key not in resolved_env.variants:
            fallback_var = (
                "normal"
                if "normal" in resolved_env.variants
                else next(iter(resolved_env.variants), "normal")
            )
            notes.append(
                f"Variante '{row.variant_key}' ausente em '{resolved_env.id}': "
                f"ajustada para '{fallback_var}'."
            )
            row.variant_key = fallback_var
            changed = True

        valid_elem_ids = {el.id for el in resolved_env.elements if el.available}
        raw_elem_ids = [str(x) for x in json_loads_list(row.active_element_ids_json)]
        filtered_elems = [eid for eid in raw_elem_ids if eid in valid_elem_ids]
        if len(filtered_elems) != len(raw_elem_ids):
            notes.append("Elementos contextuais inválidos removidos do estado restaurado.")
            row.active_element_ids_json = json.dumps(filtered_elems)
            changed = True
    else:
        if row.variant_key != "normal":
            row.variant_key = "normal"
            changed = True
        if json_loads_list(row.active_element_ids_json):
            row.active_element_ids_json = "[]"
            changed = True

    valid_layer_ids = {item.id for item in catalog.get_assets(asset_type="layer") if item.available}
    raw_layers = json_loads_list(row.active_layers_json)
    filtered_layers = [
        layer
        for layer in raw_layers
        if isinstance(layer, dict) and layer.get("asset_id") in valid_layer_ids
    ]
    if len(filtered_layers) != len(raw_layers):
        notes.append("Camadas livres inexistentes removidas do estado restaurado.")
        row.active_layers_json = json.dumps(filtered_layers)
        changed = True

    available_stingers = [
        item.id for item in catalog.get_assets(asset_type="stinger") if item.available
    ]
    if row.stinger_asset_id and row.stinger_asset_id not in available_stingers:
        fallback_stinger = available_stingers[0] if available_stingers else None
        notes.append(
            f"Stinger '{row.stinger_asset_id}' ausente: "
            f"substituído por '{fallback_stinger or 'nenhum'}'."
        )
        row.stinger_asset_id = fallback_stinger
        changed = True

    if changed:
        row.updated_at = utc_now()
        session.add(row)
        session.commit()
        session.refresh(row)
        logging.getLogger("warden_desk").info(
            "Fallback automático aplicado ao SessionState: %s", "; ".join(notes)
        )

    return notes


def _state_to_dto(
    row: SessionStateRecord,
    fallback_notes: list[str] | None = None,
) -> SessionStateDTO:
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
        fallback_notes=fallback_notes or [],
        updated_at=row.updated_at,
    )


@router.get("", response_model=SessionStateDTO)
def get_session_state(request: Request, session: SessionDep) -> SessionStateDTO:
    """Retorna o último snapshot persistido validado contra a biblioteca ativa (NF6)."""
    row = _get_or_create_state(session)
    notes = _sanitize_session_state(row, _get_catalog(request), session)
    return _state_to_dto(row, fallback_notes=notes)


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
