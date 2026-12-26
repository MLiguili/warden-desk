"""Endpoints de apoio do Warden: Campanhas, Tripulação (DP9), Bestiário e Notas (`/api`)."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlmodel import Session, select

from app.db import get_session
from app.models.db_models import (
    Campaign,
    Creature,
    CrewMember,
    SessionNote,
    SessionStateRecord,
    utc_now,
)
from app.models.schemas import (
    CampaignCreate,
    CampaignDTO,
    CampaignPatch,
    CreatureCreate,
    CreatureDTO,
    CreatureUpdate,
    CrewMemberCreate,
    CrewMemberDTO,
    CrewMemberPatch,
    NoteCategory,
    SessionNoteCreate,
    SessionNoteDTO,
    SessionNoteUpdate,
    json_loads_list,
    raise_api_error,
)

router = APIRouter(prefix="/api", tags=["warden"])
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


def _campaign_to_dto(row: Campaign) -> CampaignDTO:
    """Serializa uma `Campaign` para `CampaignDTO`."""
    return CampaignDTO(
        id=row.id,
        name=row.name,
        description=row.description,
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _crew_to_dto(row: CrewMember) -> CrewMemberDTO:
    """Serializa `CrewMember` para `CrewMemberDTO`."""
    return CrewMemberDTO(
        id=row.id,
        campaign_id=row.campaign_id,
        name=row.name,
        role_class=row.role_class,
        health=row.health,
        health_max=row.health_max,
        wounds=row.wounds,
        wounds_max=row.wounds_max,
        stress=row.stress,
        conditions=[str(c) for c in json_loads_list(row.conditions_json)],
        last_panic_result=row.last_panic_result,
        sort_order=row.sort_order,
        updated_at=row.updated_at,
    )


def _creature_to_dto(row: Creature) -> CreatureDTO:
    """Serializa `Creature` para `CreatureDTO`."""
    return CreatureDTO(
        id=row.id,
        name=row.name,
        creature_type=row.creature_type,
        combat=row.combat,
        instinct=row.instinct,
        health_max=row.health_max,
        wounds_max=row.wounds_max,
        damage=row.damage,
        tactical_behavior=row.tactical_behavior,
        notes=row.notes,
        updated_at=row.updated_at,
    )


VALID_NOTE_CATEGORIES = {"session", "location", "npc", "clue", "general"}


def _note_to_dto(row: SessionNote) -> SessionNoteDTO:
    """Serializa `SessionNote` para `SessionNoteDTO`."""
    raw_cat = (row.category or "session").lower()
    category: NoteCategory = raw_cat if raw_cat in VALID_NOTE_CATEGORIES else "session"  # type: ignore[assignment]
    return SessionNoteDTO(
        id=row.id,
        campaign_id=row.campaign_id,
        title=row.title,
        content=row.content,
        category=category,
        preset_id=row.preset_id,
        is_current=row.is_current,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _clear_other_current_notes(
    session: Session,
    campaign_id: str,
    keep_id: str | None = None,
) -> None:
    """Desmarca `is_current` nas outras notas da campanha para preservar restauração pós-F5."""
    others = session.exec(
        select(SessionNote).where(
            SessionNote.campaign_id == campaign_id,
            SessionNote.is_current == True,  # noqa: E712
        )
    ).all()
    for other in others:
        if keep_id is None or other.id != keep_id:
            other.is_current = False
            session.add(other)


# ----------------------------------------------------------------------------
# CAMPANHAS
# ----------------------------------------------------------------------------
@router.get("/campaigns", response_model=list[CampaignDTO])
def list_campaigns(session: SessionDep) -> list[CampaignDTO]:
    """Lista todas as campanhas cadastradas."""
    rows = session.exec(select(Campaign).order_by(Campaign.created_at)).all()
    return [_campaign_to_dto(row) for row in rows]


@router.post("/campaigns", response_model=CampaignDTO, status_code=status.HTTP_201_CREATED)
def create_campaign(payload: CampaignCreate, session: SessionDep) -> CampaignDTO:
    """Cria uma nova campanha e opcionalmente a define como ativa."""
    if payload.is_active:
        for existing in session.exec(select(Campaign)).all():
            existing.is_active = False
            session.add(existing)

    row = Campaign(
        name=payload.name.strip(),
        description=payload.description,
        is_active=payload.is_active,
    )
    session.add(row)
    session.flush()

    if payload.is_active:
        state_row = session.get(SessionStateRecord, 1)
        if state_row:
            state_row.active_campaign_id = row.id
            session.add(state_row)

    session.commit()
    session.refresh(row)
    return _campaign_to_dto(row)


@router.patch("/campaigns/{campaign_id}", response_model=CampaignDTO)
def update_campaign(
    campaign_id: str,
    payload: CampaignPatch,
    session: SessionDep,
) -> CampaignDTO:
    """Renomeia, edita descrição ou ativa uma campanha existente."""
    row = session.get(Campaign, campaign_id)
    if not row:
        raise_api_error(404, "CAMPAIGN_NOT_FOUND", f"Campanha '{campaign_id}' não encontrada.")

    if payload.is_active is True:
        for other in session.exec(select(Campaign)).all():
            other.is_active = other.id == row.id
            session.add(other)
        state_row = session.get(SessionStateRecord, 1)
        if state_row:
            state_row.active_campaign_id = row.id
            session.add(state_row)
    elif payload.is_active is False:
        row.is_active = False

    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.description is not None:
        row.description = payload.description
    row.updated_at = utc_now()

    session.add(row)
    session.commit()
    session.refresh(row)
    return _campaign_to_dto(row)


# ----------------------------------------------------------------------------
# TRIPULAÇÃO (DP9: Health, Wounds, Stress >= 2, Condições, Pânico)
# ----------------------------------------------------------------------------
@router.get("/crew", response_model=list[CrewMemberDTO])
def list_crew(
    session: SessionDep,
    campaign_id: str | None = Query(default=None),
) -> list[CrewMemberDTO]:
    """Lista os tripulantes da campanha ordenados por `sort_order`."""
    target_campaign = _resolve_campaign_id(session, campaign_id)
    rows = session.exec(
        select(CrewMember)
        .where(CrewMember.campaign_id == target_campaign)
        .order_by(CrewMember.sort_order, CrewMember.name)
    ).all()
    return [_crew_to_dto(row) for row in rows]


@router.post("/crew", response_model=CrewMemberDTO, status_code=status.HTTP_201_CREATED)
def create_crew_member(payload: CrewMemberCreate, session: SessionDep) -> CrewMemberDTO:
    """Cria um novo tripulante garantindo `stress >= 2` (DP9)."""
    campaign_id = _resolve_campaign_id(session, payload.campaign_id)
    existing = session.exec(select(CrewMember).where(CrewMember.campaign_id == campaign_id)).all()
    next_order = max((item.sort_order for item in existing), default=-1) + 1

    row = CrewMember(
        campaign_id=campaign_id,
        name=payload.name.strip(),
        role_class=payload.role_class.strip(),
        health=min(payload.health, payload.health_max),
        health_max=payload.health_max,
        wounds=min(payload.wounds, payload.wounds_max),
        wounds_max=payload.wounds_max,
        stress=payload.stress,
        conditions_json=json.dumps([c.strip() for c in payload.conditions if c.strip()]),
        last_panic_result=payload.last_panic_result,
        sort_order=next_order,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return _crew_to_dto(row)


@router.patch("/crew/{crew_id}", response_model=CrewMemberDTO)
def patch_crew_member(
    crew_id: str,
    payload: CrewMemberPatch,
    session: SessionDep,
) -> CrewMemberDTO:
    """Atualiza rapidamente stats, condições ou resultado de Pânico de um tripulante."""
    row = session.get(CrewMember, crew_id)
    if not row:
        raise_api_error(404, "CREW_NOT_FOUND", f"Tripulante '{crew_id}' não encontrado.")

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        row.name = str(data["name"]).strip()
    if "role_class" in data and data["role_class"] is not None:
        row.role_class = str(data["role_class"]).strip()
    if "health_max" in data and data["health_max"] is not None:
        row.health_max = int(data["health_max"])
        row.health = min(row.health, row.health_max)
    if "health" in data and data["health"] is not None:
        row.health = max(0, min(row.health_max, int(data["health"])))
    if "wounds_max" in data and data["wounds_max"] is not None:
        row.wounds_max = int(data["wounds_max"])
        row.wounds = min(row.wounds, row.wounds_max)
    if "wounds" in data and data["wounds"] is not None:
        row.wounds = max(0, min(row.wounds_max, int(data["wounds"])))
    if "stress" in data and data["stress"] is not None:
        row.stress = int(data["stress"])
    if "conditions" in data and data["conditions"] is not None:
        row.conditions_json = json.dumps(
            [str(c).strip() for c in data["conditions"] if str(c).strip()]
        )
    if "last_panic_result" in data and data["last_panic_result"] is not None:
        row.last_panic_result = str(data["last_panic_result"])
    if "sort_order" in data and data["sort_order"] is not None:
        row.sort_order = int(data["sort_order"])

    row.updated_at = utc_now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return _crew_to_dto(row)


@router.delete("/crew/{crew_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_crew_member(crew_id: str, session: SessionDep) -> None:
    """Remove um tripulante da campanha."""
    row = session.get(CrewMember, crew_id)
    if not row:
        raise_api_error(404, "CREW_NOT_FOUND", f"Tripulante '{crew_id}' não encontrado.")
    session.delete(row)
    session.commit()


# ----------------------------------------------------------------------------
# BESTIÁRIO GLOBAL (F3 — nasce vazio por direitos autorais)
# ----------------------------------------------------------------------------
@router.get("/bestiary", response_model=list[CreatureDTO])
def list_bestiary(
    session: SessionDep,
    q: str | None = Query(default=None),
) -> list[CreatureDTO]:
    """Lista ou busca criaturas cadastradas no Bestiário global."""
    rows = session.exec(select(Creature).order_by(Creature.name)).all()
    query = q.strip().lower() if q else ""
    if query:
        rows = [
            row
            for row in rows
            if query in row.name.lower()
            or query in row.creature_type.lower()
            or query in row.tactical_behavior.lower()
        ]
    return [_creature_to_dto(row) for row in rows]


@router.post("/bestiary", response_model=CreatureDTO, status_code=status.HTTP_201_CREATED)
def create_creature(payload: CreatureCreate, session: SessionDep) -> CreatureDTO:
    """Cadastra uma nova criatura no Bestiário global."""
    row = Creature(
        name=payload.name.strip(),
        creature_type=payload.creature_type.strip(),
        combat=payload.combat,
        instinct=payload.instinct,
        health_max=payload.health_max,
        wounds_max=payload.wounds_max,
        damage=payload.damage,
        tactical_behavior=payload.tactical_behavior,
        notes=payload.notes,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return _creature_to_dto(row)


@router.put("/bestiary/{creature_id}", response_model=CreatureDTO)
def update_creature(
    creature_id: str,
    payload: CreatureUpdate,
    session: SessionDep,
) -> CreatureDTO:
    """Atualiza os dados de uma criatura no Bestiário."""
    row = session.get(Creature, creature_id)
    if not row:
        raise_api_error(404, "CREATURE_NOT_FOUND", f"Criatura '{creature_id}' não encontrada.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(
                row,
                field,
                value.strip()
                if isinstance(value, str) and field in {"name", "creature_type"}
                else value,
            )
    row.updated_at = utc_now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return _creature_to_dto(row)


@router.delete("/bestiary/{creature_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_creature(creature_id: str, session: SessionDep) -> None:
    """Remove uma criatura do Bestiário."""
    row = session.get(Creature, creature_id)
    if not row:
        raise_api_error(404, "CREATURE_NOT_FOUND", f"Criatura '{creature_id}' não encontrada.")
    session.delete(row)
    session.commit()


# ----------------------------------------------------------------------------
# NOTAS DE SESSÃO (F1 — múltiplas notas, categorias, busca e autosave <= 2 s)
# ----------------------------------------------------------------------------
@router.get("/notes", response_model=list[SessionNoteDTO])
def list_notes(
    session: SessionDep,
    campaign_id: str | None = Query(default=None),
    category: Annotated[NoteCategory | None, Query()] = None,
    q: str | None = Query(default=None),
) -> list[SessionNoteDTO]:
    """Lista notas da campanha com filtros opcionais por categoria e texto (`title`/`content`)."""
    target_campaign = _resolve_campaign_id(session, campaign_id)
    stmt = select(SessionNote).where(SessionNote.campaign_id == target_campaign)
    if category is not None:
        stmt = stmt.where(SessionNote.category == category)
    rows = session.exec(
        stmt.order_by(SessionNote.is_current.desc(), SessionNote.updated_at.desc())  # type: ignore[attr-defined]
    ).all()

    query = q.strip().lower() if q else ""
    if query:
        rows = [
            row
            for row in rows
            if query in (row.title or "").lower() or query in (row.content or "").lower()
        ]
    return [_note_to_dto(row) for row in rows]


@router.post("/notes", response_model=SessionNoteDTO, status_code=status.HTTP_201_CREATED)
def create_note(payload: SessionNoteCreate, session: SessionDep) -> SessionNoteDTO:
    """Cria uma nota de sessão para a campanha, atualizando `is_current` quando ativo."""
    campaign_id = _resolve_campaign_id(session, payload.campaign_id)
    if payload.is_current:
        _clear_other_current_notes(session, campaign_id)

    clean_preset = payload.preset_id.strip() if payload.preset_id else None
    row = SessionNote(
        campaign_id=campaign_id,
        title=payload.title.strip(),
        content=payload.content,
        category=payload.category,
        preset_id=clean_preset or None,
        is_current=payload.is_current,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return _note_to_dto(row)


@router.put("/notes/{note_id}", response_model=SessionNoteDTO)
def update_note(
    note_id: str,
    payload: SessionNoteUpdate,
    session: SessionDep,
) -> SessionNoteDTO:
    """Salva alterações da nota de sessão (autosave <= 2 s e troca de nota ativa)."""
    row = session.get(SessionNote, note_id)
    if not row:
        raise_api_error(404, "NOTE_NOT_FOUND", f"Nota '{note_id}' não encontrada.")

    if payload.title is not None:
        clean_title = payload.title.strip()
        if clean_title:
            row.title = clean_title
    if payload.content is not None:
        row.content = payload.content
    if payload.category is not None:
        row.category = payload.category
    if "preset_id" in payload.model_fields_set:
        clean_preset = payload.preset_id.strip() if payload.preset_id else None
        row.preset_id = clean_preset or None
    if payload.is_current is not None:
        if payload.is_current:
            _clear_other_current_notes(session, row.campaign_id, keep_id=row.id)
        row.is_current = payload.is_current
    row.updated_at = utc_now()

    session.add(row)
    session.commit()
    session.refresh(row)
    return _note_to_dto(row)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: str, session: SessionDep) -> None:
    """Remove uma nota de sessão promovendo a mais recente caso fosse a ativa."""
    row = session.get(SessionNote, note_id)
    if not row:
        raise_api_error(404, "NOTE_NOT_FOUND", f"Nota '{note_id}' não encontrada.")
    was_current = row.is_current
    campaign_id = row.campaign_id
    session.delete(row)
    session.flush()

    if was_current:
        fallback = session.exec(
            select(SessionNote)
            .where(SessionNote.campaign_id == campaign_id)
            .order_by(SessionNote.updated_at.desc())  # type: ignore[attr-defined]
        ).first()
        if fallback:
            fallback.is_current = True
            session.add(fallback)
    session.commit()
