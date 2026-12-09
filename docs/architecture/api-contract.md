# Contrato de API — Warden Desk

Todas as rotas da API vivem sob o prefixo `/api` e trocam exclusivamente JSON (exceto `/api/media/{asset_id}`, que faz streaming binário de áudio). O FastAPI gera automaticamente a documentação viva OpenAPI em `/docs` e `/openapi.json`.

---

## 1. Schemas Pydantic Principais (DTOs)

```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class CreditInfo(BaseModel):
    """Metadados obrigatórios de atribuição e licença (E3)."""

    author: str
    source_url: str
    license: str


class AudioAssetDTO(BaseModel):
    """Representação pública de um arquivo de áudio do catálogo."""

    id: str
    title: str
    type: Literal["music", "ambience", "variant", "element", "layer", "sfx", "stinger"]
    zone_id: str | None = None
    category: str | None = None
    tags: list[str] = Field(default_factory=list)
    duration_sec: float | None = None
    loudness_lufs: float | None = None
    loop_start: float | None = None
    loop_end: float | None = None
    duck_music: bool = False
    is_favorite: bool = False
    available: bool = True
    media_url: str  # "/api/media/{id}"
    credit: CreditInfo


class MoodZoneDTO(BaseModel):
    """Zona da Roda de Mood (ou Modo Combate)."""

    id: str
    name: str
    position: Literal["ring", "center", "combat"]
    order: int
    accent_token: str
    track_ids: list[str]
    track_count: int


class EnvironmentElementDTO(BaseModel):
    """Elemento contextual ligado a um ambiente (máx. 5)."""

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
    category: Literal["ship", "station", "surface", "custom"]
    icon: str | None = None
    tags: list[str] = Field(default_factory=list)
    is_favorite: bool = False
    variants: dict[Literal["normal", "emergency", "no_power"], str]  # variant -> asset_id
    elements: list[EnvironmentElementDTO] = Field(default_factory=list, max_length=5)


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
    variant_key: Literal["normal", "emergency", "no_power"] = "normal"
    intensity: float = Field(default=0.75, ge=0.0, le=1.0)
    active_element_ids: list[str] = Field(default_factory=list)
    active_layers: list[LayerSlotDTO] = Field(default_factory=list, max_length=4)
    volumes: MixerVolumesDTO = Field(default_factory=MixerVolumesDTO)
    stinger_asset_id: str | None = None
    is_paused: bool = False
    is_panic_muted: bool = False
    updated_at: datetime


class ScenePresetCreate(BaseModel):
    """Payload de criação/atualização de Preset de Cena."""

    campaign_id: str
    name: str = Field(min_length=1, max_length=80)
    mood_zone_id: str = "silence"
    combat_mode: bool = False
    environment_id: str | None = None
    variant_key: Literal["normal", "emergency", "no_power"] = "normal"
    intensity: float = Field(default=0.75, ge=0.0, le=1.0)
    active_element_ids: list[str] = Field(default_factory=list)
    active_layers: list[LayerSlotDTO] = Field(default_factory=list, max_length=4)
    volumes: MixerVolumesDTO = Field(default_factory=MixerVolumesDTO)
    stinger_asset_id: str | None = None
    scene_objective: str = ""
    scene_threat_clock: str = ""


class ValidationIssueDTO(BaseModel):
    """Item de diagnóstico da validação da biblioteca (E4)."""

    severity: Literal["error", "warning"]
    code: str  # "MISSING_FILE", "EMPTY_FILE", "PATH_TRAVERSAL", "MP3_LOOP_RISK", "MISSING_CREDIT", "ORPHAN_FILE"
    asset_id: str | None = None
    file: str | None = None
    message: str
```

---

## 2. Lista de Endpoints REST

### 2.1 Sistema e Configuração
| Método | Rota | Descrição | Status |
|---|---|---|---|
| `GET` | `/api/health` | Healthcheck (`status`, `version`, `audio_dir_ok`, `db_ok`) | `200` |
| `GET` | `/api/config` | Configurações seguras para o front-end (`crossfade_seconds`, `combat_crossfade_seconds`, `audio_dir_configured`) | `200` |

### 2.2 Biblioteca de Áudio e Mídia (Épico E + A/B/C)
| Método | Rota | Descrição | Status |
|---|---|---|---|
| `GET` | `/api/library` | Catálogo consolidado (`zones`, `environments`, `assets`, `layers`, `sfx`, `stingers`) | `200` |
| `GET` | `/api/library/assets` | Lista `AudioAssetDTO` com filtros opcionais `?type=&zone_id=&category=&q=` | `200` |
| `GET` | `/api/library/zones` | Lista `MoodZoneDTO` (8 borda + centro + combate) | `200` |
| `GET` | `/api/library/environments` | Lista `EnvironmentDTO` com filtros `?category=&favorite=&q=` | `200` |
| `GET` | `/api/library/sfx` | Lista SFX e Stingers com filtros `?category=&favorite=&q=` | `200` |
| `GET` | `/api/library/validation` | Relatório E4 (`total_assets`, `available_count`, `errors`, `warnings`, `orphan_files`) | `200` |
| `POST` | `/api/library/reload` | Recarrega e revalida `library.yaml` sem reiniciar o servidor | `200` |
| `GET` | `/api/library/credits` | Lista consolidada de créditos (autor, título, fonte, licença) para tela Créditos (E3) | `200` |
| `PUT` | `/api/library/favorites/{target_type}/{target_id}` | Marca/desmarca favorito (`{ "is_favorite": true }`) para `environment` ou `sfx` | `200` |
| `GET` | `/api/media/{asset_id}` | Streaming de áudio com `Accept-Ranges: bytes` (`200`/`206`), `ETag` e proteção contra *path traversal* | `200`, `206`, `404` |

### 2.3 Estado da Sessão (ADR-006 / D6 / NF6)
| Método | Rota | Descrição | Status |
|---|---|---|---|
| `GET` | `/api/session-state` | Retorna o último `SessionStateDTO` persistido no SQLite | `200` |
| `PUT` | `/api/session-state` | Substitui/salva o snapshot do estado atual (incrementa `version`) | `200` |
| `PATCH` | `/api/session-state` | Atualização parcial (ex.: apenas `volumes` ou `combat_mode`) | `200` |

### 2.4 Presets de Cena (Épico D5)
| Método | Rota | Descrição | Status |
|---|---|---|---|
| `GET` | `/api/presets?campaign_id=` | Lista presets ordenados por `sort_order` | `200` |
| `POST` | `/api/presets` | Cria novo preset de cena | `201` |
| `PUT` | `/api/presets/{preset_id}` | Atualiza preset existente (renomear, atualizar com estado atual, editar objetivo/ameaça) | `200`, `404` |
| `POST` | `/api/presets/{preset_id}/duplicate` | Duplica um preset existente | `201`, `404` |
| `PATCH` | `/api/presets/reorder` | Reordena abas (`{ "ordered_ids": ["id1", "id2", ...] }`) | `200` |
| `DELETE` | `/api/presets/{preset_id}` | Remove preset | `204`, `404` |

### 2.5 Campanhas e Apoio do Warden (Épico F)
| Método | Rota | Descrição | Status |
|---|---|---|---|
| `GET` | `/api/campaigns` | Lista campanhas | `200` |
| `POST` | `/api/campaigns` | Cria campanha | `201` |
| `PATCH` | `/api/campaigns/{campaign_id}` | Renomeia/ativa campanha | `200`, `404` |
| `GET` | `/api/crew?campaign_id=` | Lista tripulantes da campanha | `200` |
| `POST` | `/api/crew` | Cria tripulante (DP9) | `201` |
| `PATCH` | `/api/crew/{crew_id}` | Atualização rápida (`health`, `wounds`, `stress >= 2`, `conditions`, `last_panic_result`) | `200`, `404` |
| `DELETE` | `/api/crew/{crew_id}` | Remove tripulante | `204`, `404` |
| `GET` | `/api/bestiary?q=` | Lista/busca criaturas no bestiário global (vazio por padrão — F3) | `200` |
| `POST` | `/api/bestiary` | Cria criatura | `201` |
| `PUT` | `/api/bestiary/{creature_id}` | Atualiza criatura | `200`, `404` |
| `DELETE` | `/api/bestiary/{creature_id}` | Remove criatura | `204`, `404` |
| `GET` | `/api/notes?campaign_id=` | Lista notas de sessão | `200` |
| `POST` | `/api/notes` | Cria nota de sessão | `201` |
| `PUT` | `/api/notes/{note_id}` | Autosave da nota (`content`, `title`) | `200`, `404` |
| `DELETE` | `/api/notes/{note_id}` | Remove nota | `204`, `404` |

---

## 3. Padrão de Erros HTTP

Todas as respostas `4xx`/`5xx` seguem um envelope consistente:

```json
{
  "detail": {
    "code": "ASSET_NOT_FOUND",
    "message": "Asset 'sfx_airlock_01' não encontrado ou indisponível no disco."
  }
}
```
