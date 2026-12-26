"""Endpoints do catálogo da biblioteca de áudio, validação e créditos (`/api/library`)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlmodel import Session, select

from app.db import get_session
from app.models.db_models import Favorite
from app.models.schemas import (
    AudioAssetDTO,
    CreditsResponseDTO,
    CustomEnvironmentUpsertRequest,
    EnvironmentDTO,
    FavoriteResponse,
    FavoriteTargetType,
    FavoriteUpdateRequest,
    LibraryResponseDTO,
    MoodZoneDTO,
    ValidationReportDTO,
)
from app.services.catalog_service import CatalogService
from app.services.custom_env_service import (
    create_custom_environment,
    delete_custom_environment,
    load_custom_environments,
    update_custom_environment,
)

router = APIRouter(prefix="/api/library", tags=["library"])
SessionDep = Annotated[Session, Depends(get_session)]


def get_catalog(request: Request) -> CatalogService:
    """Obtém a instância compartilhada de `CatalogService` da aplicação."""
    return request.app.state.catalog


CatalogDep = Annotated[CatalogService, Depends(get_catalog)]


def _load_favorites_sets(session: Session) -> tuple[set[str], set[str]]:
    """Carrega os conjuntos de IDs favoritados para ambientes e SFX."""
    rows = session.exec(select(Favorite)).all()
    env_favs = {row.target_id for row in rows if row.target_type == "environment"}
    sfx_favs = {row.target_id for row in rows if row.target_type == "sfx"}
    return env_favs, sfx_favs


@router.get("", response_model=LibraryResponseDTO)
def get_full_library(
    catalog: CatalogDep,
    session: SessionDep,
) -> LibraryResponseDTO:
    """Retorna o catálogo consolidado completo mesclando ambientes personalizados."""
    env_favs, sfx_favs = _load_favorites_sets(session)
    custom_envs = load_custom_environments(session, catalog, env_favorites=env_favs)
    return catalog.get_library(
        env_favorites=env_favs,
        sfx_favorites=sfx_favs,
        custom_environments=custom_envs,
    )


@router.get("/assets", response_model=list[AudioAssetDTO])
def list_assets(
    catalog: CatalogDep,
    session: SessionDep,
    type: str | None = Query(default=None),
    zone_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[AudioAssetDTO]:
    """Lista assets de áudio com filtros opcionais por tipo, zona, categoria e busca."""
    _, sfx_favs = _load_favorites_sets(session)
    return catalog.get_assets(
        asset_type=type,
        zone_id=zone_id,
        category=category,
        query=q,
        sfx_favorites=sfx_favs,
    )


@router.get("/zones", response_model=list[MoodZoneDTO])
def list_zones(catalog: CatalogDep) -> list[MoodZoneDTO]:
    """Lista as 10 zonas da Roda de Mood + Modo Combate com contagem de faixas."""
    return catalog.get_zones()


@router.get("/environments", response_model=list[EnvironmentDTO])
def list_environments(
    catalog: CatalogDep,
    session: SessionDep,
    category: str | None = Query(default=None),
    favorite: bool | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[EnvironmentDTO]:
    """Lista ambientes do manifesto e personalizados com variantes e elementos."""
    env_favs, _ = _load_favorites_sets(session)
    custom_envs = load_custom_environments(session, catalog, env_favorites=env_favs)
    return catalog.get_environments(
        category=category,
        favorite=favorite,
        query=q,
        env_favorites=env_favs,
        custom_environments=custom_envs,
    )


@router.post("/environments", response_model=EnvironmentDTO, status_code=201)
def create_environment(
    payload: CustomEnvironmentUpsertRequest,
    catalog: CatalogDep,
    session: SessionDep,
) -> EnvironmentDTO:
    """Cria um ambiente personalizado persistido no SQLite (Issue #15)."""
    return create_custom_environment(session, catalog, payload)


@router.put("/environments/{env_id}", response_model=EnvironmentDTO)
def update_environment(
    env_id: str,
    payload: CustomEnvironmentUpsertRequest,
    catalog: CatalogDep,
    session: SessionDep,
) -> EnvironmentDTO:
    """Atualiza um ambiente personalizado protegendo ambientes do `library.yaml`."""
    return update_custom_environment(session, catalog, env_id, payload)


@router.delete("/environments/{env_id}", status_code=204)
def remove_environment(
    env_id: str,
    catalog: CatalogDep,
    session: SessionDep,
) -> Response:
    """Exclui um ambiente personalizado protegendo ambientes do `library.yaml`."""
    delete_custom_environment(session, catalog, env_id)
    return Response(status_code=204)


@router.get("/sfx", response_model=list[AudioAssetDTO])
def list_sfx(
    catalog: CatalogDep,
    session: SessionDep,
    category: str | None = Query(default=None),
    favorite: bool | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[AudioAssetDTO]:
    """Lista SFX e Stingers filtráveis por categoria, favoritos e texto."""
    _, sfx_favs = _load_favorites_sets(session)
    return catalog.get_sfx(
        category=category,
        favorite=favorite,
        query=q,
        sfx_favorites=sfx_favs,
    )


@router.get("/validation", response_model=ValidationReportDTO)
def get_validation(catalog: CatalogDep) -> ValidationReportDTO:
    """Retorna o relatório de diagnóstico E4 da biblioteca de áudio."""
    return catalog.get_validation_report()


@router.post("/reload", response_model=ValidationReportDTO)
def reload_library(catalog: CatalogDep) -> ValidationReportDTO:
    """Recarrega e revalida `library.yaml` a partir do disco sem reiniciar o servidor."""
    return catalog.reload()


@router.get("/credits", response_model=CreditsResponseDTO)
def get_credits(catalog: CatalogDep) -> CreditsResponseDTO:
    """Retorna a lista de atribuições TASL e o Markdown consolidado para créditos."""
    return catalog.get_credits()


@router.put(
    "/favorites/{target_type}/{target_id}",
    response_model=FavoriteResponse,
)
def set_favorite(
    target_type: FavoriteTargetType,
    target_id: str,
    payload: FavoriteUpdateRequest,
    session: SessionDep,
) -> FavoriteResponse:
    """Marca ou desmarca um ambiente ou SFX como favorito no SQLite."""
    existing = session.get(Favorite, (target_type, target_id))
    if payload.is_favorite and not existing:
        session.add(Favorite(target_type=target_type, target_id=target_id))
        session.commit()
    elif not payload.is_favorite and existing:
        session.delete(existing)
        session.commit()

    return FavoriteResponse(
        target_type=target_type,
        target_id=target_id,
        is_favorite=payload.is_favorite,
    )
