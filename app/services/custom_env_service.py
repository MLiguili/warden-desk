"""Serviço de persistência e validação de ambientes personalizados (Issue #15)."""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

from sqlmodel import Session, select

from app.models.db_models import CustomEnvironment, Favorite, utc_now
from app.models.schemas import (
    CustomEnvironmentUpsertRequest,
    EnvironmentDTO,
    EnvironmentElementDTO,
    VariantKey,
    json_loads_list,
    raise_api_error,
)
from app.services.catalog_service import VALID_VARIANT_KEYS, CatalogService

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(text: str, fallback: str = "ambiente") -> str:
    """Converte texto livre em slug seguro para IDs de ambiente e elemento."""
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = _SLUG_RE.sub("_", normalized.lower()).strip("_")
    return slug or fallback


def _safe_json_dict(raw: str) -> dict[str, Any]:
    """Faz parse defensivo de um objeto JSON salvo em coluna de texto."""
    try:
        parsed = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _generate_unique_env_id(
    requested_id: str | None,
    name: str,
    session: Session,
    catalog: CatalogService,
) -> str:
    """Gera um identificador único que não colide com `library.yaml` nem SQLite."""
    base = _slugify(requested_id or name, fallback="ambiente")
    if not requested_id and not base.startswith("custom_"):
        base = f"custom_{base}"

    candidate = base
    counter = 2
    while catalog.has_manifest_environment(candidate) or session.get(CustomEnvironment, candidate):
        candidate = f"{base}_{counter}"
        counter += 1
    return candidate


def _validate_and_normalize_payload(
    payload: CustomEnvironmentUpsertRequest,
    catalog: CatalogService,
) -> tuple[dict[VariantKey, str], list[dict[str, Any]]]:
    """Valida variante `normal` obrigatória, existência dos assets e até 5 elementos."""
    variants_clean: dict[VariantKey, str] = {}
    for key in VALID_VARIANT_KEYS:
        raw_asset_id = payload.variants.get(key)
        if raw_asset_id and str(raw_asset_id).strip():
            asset_id = str(raw_asset_id).strip()
            if not catalog.has_asset(asset_id):
                raise_api_error(
                    422,
                    "ASSET_NOT_FOUND",
                    f"Asset '{asset_id}' da variante '{key}' não existe na biblioteca.",
                )
            variants_clean[key] = asset_id

    if "normal" not in variants_clean:
        raise_api_error(
            422,
            "MISSING_NORMAL_VARIANT",
            "A variante 'normal' (Som Base) é obrigatória para criar um ambiente.",
        )

    elements_clean: list[dict[str, Any]] = []
    seen_elem_ids: set[str] = set()
    for idx, elem in enumerate(payload.elements[:5]):
        asset_id = elem.asset_id.strip()
        if not catalog.has_asset(asset_id):
            raise_api_error(
                422,
                "ASSET_NOT_FOUND",
                f"Asset '{asset_id}' do elemento '{elem.name}' não existe na biblioteca.",
            )
        base_elem_id = _slugify(elem.id or elem.name or f"elem_{idx + 1}", f"elem_{idx + 1}")
        elem_id = base_elem_id
        suffix = 2
        while elem_id in seen_elem_ids:
            elem_id = f"{base_elem_id}_{suffix}"
            suffix += 1
        seen_elem_ids.add(elem_id)

        elements_clean.append(
            {
                "id": elem_id,
                "name": elem.name.strip(),
                "icon": elem.icon.strip() if elem.icon else None,
                "asset_id": asset_id,
                "default_gain": float(elem.default_gain),
            }
        )

    return variants_clean, elements_clean


def serialize_custom_environment(
    row: CustomEnvironment,
    catalog: CatalogService,
    env_favorites: set[str] | None = None,
) -> EnvironmentDTO:
    """Converte um registro `CustomEnvironment` em `EnvironmentDTO` com `is_custom=True`."""
    favs = env_favorites or set()
    raw_variants = _safe_json_dict(row.variants_json)
    variants: dict[VariantKey, str] = {}
    for key in VALID_VARIANT_KEYS:
        val = raw_variants.get(key)
        if val:
            variants[key] = str(val)

    elements: list[EnvironmentElementDTO] = []
    for raw_elem in json_loads_list(row.elements_json)[:5]:
        if not isinstance(raw_elem, dict) or not raw_elem.get("asset_id"):
            continue
        asset_id = str(raw_elem["asset_id"])
        elements.append(
            EnvironmentElementDTO(
                id=str(raw_elem.get("id") or asset_id),
                name=str(raw_elem.get("name") or asset_id),
                icon=raw_elem.get("icon"),
                asset_id=asset_id,
                default_gain=float(raw_elem.get("default_gain", 0.7)),
                available=catalog.is_asset_available(asset_id),
            )
        )

    tags = [str(tag) for tag in json_loads_list(row.tags_json)]
    category = (
        row.category if row.category in {"ship", "station", "surface", "custom"} else "custom"
    )
    return EnvironmentDTO(
        id=row.id,
        name=row.name,
        category=category,  # type: ignore[arg-type]
        icon=row.icon,
        tags=tags,
        is_favorite=row.id in favs,
        is_custom=True,
        variants=variants,
        elements=elements,
    )


def load_custom_environments(
    session: Session,
    catalog: CatalogService,
    env_favorites: set[str] | None = None,
) -> list[EnvironmentDTO]:
    """Carrega todos os ambientes personalizados do SQLite ordenados por criação/nome."""
    stmt = select(CustomEnvironment).order_by(CustomEnvironment.created_at, CustomEnvironment.name)
    rows = session.exec(stmt).all()
    return [serialize_custom_environment(row, catalog, env_favorites) for row in rows]


def create_custom_environment(
    session: Session,
    catalog: CatalogService,
    payload: CustomEnvironmentUpsertRequest,
) -> EnvironmentDTO:
    """Valida e persiste um novo ambiente personalizado no SQLite."""
    clean_name = payload.name.strip()
    if not clean_name:
        raise_api_error(422, "INVALID_NAME", "O nome do ambiente não pode ficar vazio.")

    variants_clean, elements_clean = _validate_and_normalize_payload(payload, catalog)
    env_id = _generate_unique_env_id(payload.id, clean_name, session, catalog)

    row = CustomEnvironment(
        id=env_id,
        name=clean_name,
        category=payload.category,
        icon=payload.icon.strip() if payload.icon else None,
        tags_json=json.dumps([t.strip() for t in payload.tags if t.strip()]),
        variants_json=json.dumps(variants_clean),
        elements_json=json.dumps(elements_clean),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return serialize_custom_environment(row, catalog)


def update_custom_environment(
    session: Session,
    catalog: CatalogService,
    env_id: str,
    payload: CustomEnvironmentUpsertRequest,
) -> EnvironmentDTO:
    """Atualiza um ambiente personalizado existente protegendo ambientes do `library.yaml`."""
    if catalog.has_manifest_environment(env_id):
        raise_api_error(
            409,
            "ENVIRONMENT_READONLY",
            f"Ambiente '{env_id}' vem do library.yaml e não pode ser editado pela API.",
        )

    row = session.get(CustomEnvironment, env_id)
    if not row:
        raise_api_error(404, "ENVIRONMENT_NOT_FOUND", f"Ambiente '{env_id}' não encontrado.")

    clean_name = payload.name.strip()
    if not clean_name:
        raise_api_error(422, "INVALID_NAME", "O nome do ambiente não pode ficar vazio.")

    variants_clean, elements_clean = _validate_and_normalize_payload(payload, catalog)
    row.name = clean_name
    row.category = payload.category
    row.icon = payload.icon.strip() if payload.icon else None
    row.tags_json = json.dumps([t.strip() for t in payload.tags if t.strip()])
    row.variants_json = json.dumps(variants_clean)
    row.elements_json = json.dumps(elements_clean)
    row.updated_at = utc_now()
    session.add(row)
    session.commit()
    session.refresh(row)

    fav_exists = session.get(Favorite, ("environment", env_id)) is not None
    favs = {env_id} if fav_exists else set()
    return serialize_custom_environment(row, catalog, favs)


def delete_custom_environment(
    session: Session,
    catalog: CatalogService,
    env_id: str,
) -> None:
    """Remove um ambiente personalizado protegendo ambientes vindos do `library.yaml`."""
    if catalog.has_manifest_environment(env_id):
        raise_api_error(
            409,
            "ENVIRONMENT_READONLY",
            f"Ambiente '{env_id}' vem do library.yaml e não pode ser excluído pela API.",
        )

    row = session.get(CustomEnvironment, env_id)
    if not row:
        raise_api_error(404, "ENVIRONMENT_NOT_FOUND", f"Ambiente '{env_id}' não encontrado.")

    fav = session.get(Favorite, ("environment", env_id))
    if fav:
        session.delete(fav)
    session.delete(row)
    session.commit()
