# Modelo de Dados Detalhado — Warden Desk

Este documento especifica todas as entidades de domínio definidas na seção 2 do PRD v2, distinguindo claramente:
- **Catálogo Declarativo (`library.yaml`):** mídia, zonas de mood, ambientes, variantes, elementos, camadas e SFX (carregado e validado em memória pelo `CatalogService` — ADR-005).
- **Persistência Relacional (`SQLite` via SQLModel):** campanha, presets de cena, favoritos, tripulação, bestiário, notas de sessão e estado da sessão (ADR-002).

---

## 1. Diagrama Entidade-Relacionamento (ER)

```mermaid
erDiagram
    CAMPANHA ||--o{ PRESET_CENA : possui
    CAMPANHA ||--o{ TRIPULANTE : possui
    CAMPANHA ||--o{ NOTA_SESSAO : possui
    CAMPANHA ||--o| ESTADO_SESSAO : ativa

    ZONA_MOOD ||--o{ FAIXA_MUSICA : playlist
    AMBIENTE ||--|{ VARIANTE : possui
    AMBIENTE ||--o{ ELEMENTO : possui

    AUDIO_ASSET ||--o{ FAIXA_MUSICA : referencia
    AUDIO_ASSET ||--o{ VARIANTE : referencia
    AUDIO_ASSET ||--o{ ELEMENTO : referencia
    AUDIO_ASSET ||--o{ CAMADA : referencia
    AUDIO_ASSET ||--o{ SFX : referencia

    PRESET_CENA }o--|| ZONA_MOOD : usa
    PRESET_CENA }o--o| AMBIENTE : usa
    PRESET_CENA }o--o{ CAMADA : slots_1_a_4

    FAVORITO }o--o| AUDIO_ASSET : marca_sfx
    FAVORITO }o--o| AMBIENTE : marca_ambiente

    CRIATURA {
        string id PK
        string name
        string creature_type
        int combat
        int instinct
        int health_max
        int wounds_max
        string damage
        string tactical_behavior
        string notes
    }
```

---

## 2. Entidades do Catálogo Declarativo (`library.yaml`)

Estas entidades são imutáveis em runtime (editadas via `library.yaml` ou geradas pelo `scripts/prepare_audio.py`) e expostas pela API `/api/library`.

### 2.1 `AudioAsset` (entidade base de mídia)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `id` | `string` (slug `^[a-z0-9][a-z0-9_-]*$`) | Sim (PK) | Identificador único estável do asset |
| `title` | `string` | Sim | Nome legível exibido na UI (faixa, SFX, elemento, camada) |
| `file` | `string` | Sim | Caminho relativo à pasta `WARDEN_AUDIO_DIR` (ex.: `music/paranoia_01.ogg`) |
| `type` | `enum` | Sim | `music \| ambience \| variant \| element \| layer \| sfx \| stinger` |
| `tags` | `list[string]` | Não (`[]`) | Tags livres para busca (ex.: `["metal", "alarme", "nave"]`) |
| `duration_sec` | `float \| null` | Não | Duração em segundos (preenchida pelo `prepare_audio.py` ou probe) |
| `loudness_lufs` | `float \| null` | Não | Loudness integrado medido (ex.: `-16.0`) |
| `loop_start` | `float \| null` | Não | Ponto opcional de início de loop (segundos) |
| `loop_end` | `float \| null` | Não | Ponto opcional de fim de loop (segundos) |
| `author` | `string` | Sim | Autor/criador (obrigatório para Créditos — E3) |
| `source_url` | `string` | Sim | URL da fonte original |
| `license` | `string` | Sim | Licença (ex.: `CC0`, `CC-BY 4.0`, `Uso Pessoal`) |
| `available` | `bool` (computado) | — | `true` se o arquivo existe, é seguro e legível no disco |

### 2.2 `ZonaMood` (`zones[]` no `library.yaml`)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `id` | `string` (PK) | Sim | `routine`, `mystery`, `hunt`, `panic`, `horror`, `tragedy`, `isolation`, `paranoia`, `silence`, `combat` |
| `name` | `string` | Sim | Nome exibido na roda (ex.: `"Paranoia"`, `"Silêncio / Neutro"`) |
| `position` | `enum` | Sim | `ring \| center \| combat` |
| `order` | `int` | Sim | Ordem horária na roda (`0..7` para borda, `-1` centro, `99` combate) |
| `accent_token` | `string` | Sim | Nome do tema/cor CSS (ex.: `"paranoia"`, `"combat"`) |

### 2.3 `Faixa` (`music_tracks` — projeção de `AudioAsset` com `type == "music"`)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `asset_id` | `string` (FK → `AudioAsset.id`) | Sim | Referência ao arquivo de áudio |
| `zone_id` | `string` (FK → `ZonaMood.id`) | Sim | Zona de mood (ou `combat`) à qual a faixa pertence |

### 2.4 `Ambiente` (`environments[]` no `library.yaml`)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `id` | `string` (PK) | Sim | Identificador estável (ex.: `industrial_freighter`) |
| `name` | `string` | Sim | Nome exibido (ex.: `"Cargueiro Industrial"`) |
| `category` | `enum` | Sim | `ship \| station \| surface \| custom` |
| `icon` | `string` | Não | Nome do ícone (Lucide/Tabler) ou miniatura |
| `tags` | `list[string]` | Não (`[]`) | Tags para busca no catálogo |

### 2.5 `Variante` (aninhada em `Ambiente.variants`)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `environment_id` | `string` (FK → `Ambiente.id`) | Sim | Ambiente dono da variante |
| `key` | `enum` | Sim | `normal \| emergency \| no_power` |
| `asset_id` | `string` (FK → `AudioAsset.id`) | Sim | Asset de loop (`type: ambience` ou `variant`) |

> **Regra:** Todo ambiente deve ter pelo menos a variante `normal`. Variantes ausentes (`emergency` / `no_power`) ficam desabilitadas na UI (B2).

### 2.6 `Elemento` (aninhado em `Ambiente.elements`, máx. 5 por ambiente)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `id` | `string` (PK) | Sim | Identificador do elemento (ex.: `freighter_steam`) |
| `environment_id` | `string` (FK → `Ambiente.id`) | Sim | Ambiente ao qual pertence |
| `name` | `string` | Sim | Rótulo curto no botão (ex.: `"Vapor"`, `"Faíscas"`) |
| `icon` | `string` | Não | Ícone opcional |
| `asset_id` | `string` (FK → `AudioAsset.id`) | Sim | Asset de loop (`type: element`) |
| `default_gain` | `float` (`0.0..1.0`) | Não (`0.7`) | Ganho relativo inicial |

### 2.7 `Camada` (projeção de `AudioAsset` com `type == "layer"`)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `asset_id` | `string` (PK / FK → `AudioAsset.id`) | Sim | Loop livre adicionável nos slots 1..4 |
| `category` | `string` | Não | Categoria auxiliar para o seletor de camadas |

### 2.8 `SFX` (projeção de `AudioAsset` com `type in ("sfx", "stinger")`)
| Campo | Tipo | Obrigatório | Descrição |
|---|---|---|---|
| `asset_id` | `string` (PK / FK → `AudioAsset.id`) | Sim | Som único ou Stinger |
| `category` | `enum` | Sim | `ship_mech \| alert_combat \| creature_horror \| human \| ambience` |
| `is_stinger` | `bool` | Sim | `true` se `type == "stinger"` |
| `duck_music` | `bool` | Não (`true` p/ stinger) | Aplica ducking de −6 dB por 2 s na música (C3) |

---

## 3. Entidades Persistidas no SQLite (`data/warden_desk.db`)

Todas as tabelas usam chaves primárias `TEXT` (UUID v4) ou `INTEGER` autoincremental, com timestamps ISO-8601 UTC (`created_at`, `updated_at`).

### 3.1 `campaigns` (`Campanha`)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `id` | `TEXT` | `PK` | UUID da campanha |
| `name` | `TEXT` | `NOT NULL` | Nome da campanha (ex.: `"Another Bug Hunt"`) |
| `description` | `TEXT` | `DEFAULT ''` | Resumo/sinopse |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT 1` | Campanha ativa no MVP (1 ativa por vez) |
| `created_at` | `DATETIME` | `NOT NULL` | Data de criação |
| `updated_at` | `DATETIME` | `NOT NULL` | Última atualização |

### 3.2 `scene_presets` (`PresetCena`)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `id` | `TEXT` | `PK` | UUID do preset |
| `campaign_id` | `TEXT` | `FK -> campaigns.id ON DELETE CASCADE` | Campanha dona do preset |
| `name` | `TEXT` | `NOT NULL` | Nome exibido na aba (ex.: `"Ponte de Comando"`) |
| `sort_order` | `INTEGER` | `NOT NULL DEFAULT 0` | Ordem das abas (reordenação D5) |
| `mood_zone_id` | `TEXT` | `NOT NULL DEFAULT 'silence'` | ID da `ZonaMood` |
| `combat_mode` | `BOOLEAN` | `NOT NULL DEFAULT 0` | Combate ativo/inativo |
| `environment_id` | `TEXT` | `NULL` | ID do `Ambiente` (null = sem ambiente) |
| `variant_key` | `TEXT` | `NOT NULL DEFAULT 'normal'` | `normal \| emergency \| no_power` |
| `intensity` | `REAL` | `NOT NULL DEFAULT 0.75` | Intensidade do ambiente (`0.0..1.0`) |
| `active_element_ids_json` | `TEXT` | `NOT NULL DEFAULT '[]'` | JSON array de IDs de `Elemento` ativos |
| `active_layers_json` | `TEXT` | `NOT NULL DEFAULT '[]'` | JSON array de até 4 slots `{ slot, asset_id, volume, enabled }` |
| `vol_master` | `REAL` | `NOT NULL DEFAULT 0.85` | Volume Master (`0.0..1.0`) |
| `vol_music` | `REAL` | `NOT NULL DEFAULT 0.75` | Volume Música (`0.0..1.0`) |
| `vol_ambience` | `REAL` | `NOT NULL DEFAULT 0.75` | Volume Ambiente (`0.0..1.0`) |
| `vol_sfx` | `REAL` | `NOT NULL DEFAULT 0.85` | Volume SFX (`0.0..1.0`) |
| `stinger_asset_id` | `TEXT` | `NULL` | Stinger selecionado para a cena |
| `scene_objective` | `TEXT` | `NOT NULL DEFAULT ''` | Objetivo da cena (F1) |
| `scene_threat_clock` | `TEXT` | `NOT NULL DEFAULT ''` | Ameaça / clock da cena (F1) |
| `created_at` | `DATETIME` | `NOT NULL` | Data de criação |
| `updated_at` | `DATETIME` | `NOT NULL` | Última atualização |

### 3.3 `session_state` (`EstadoSessao` — registro singleton `id = 1`)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `id` | `INTEGER` | `PK CHECK (id = 1)` | Registro único da sessão atual |
| `version` | `INTEGER` | `NOT NULL DEFAULT 1` | Versão monotônica (preparo Fase 2 / concorrência otimista) |
| `active_campaign_id` | `TEXT` | `FK -> campaigns.id ON DELETE SET NULL` | Campanha carregada |
| `active_preset_id` | `TEXT` | `FK -> scene_presets.id ON DELETE SET NULL` | Último preset aplicado |
| `is_preset_modified` | `BOOLEAN` | `NOT NULL DEFAULT 0` | Indica divergência do preset ativo |
| `mood_zone_id` | `TEXT` | `NOT NULL DEFAULT 'silence'` | Zona atual na roda |
| `previous_mood_zone_id` | `TEXT` | `NULL` | Zona anterior para retorno pós-Combate (A3) |
| `combat_mode` | `BOOLEAN` | `NOT NULL DEFAULT 0` | Modo Combate ativo |
| `environment_id` | `TEXT` | `NULL` | Ambiente ativo |
| `variant_key` | `TEXT` | `NOT NULL DEFAULT 'normal'` | Variante ativa |
| `intensity` | `REAL` | `NOT NULL DEFAULT 0.75` | Intensidade (`0.0..1.0`) |
| `active_element_ids_json` | `TEXT` | `NOT NULL DEFAULT '[]'` | Elementos ligados |
| `active_layers_json` | `TEXT` | `NOT NULL DEFAULT '[]'` | Até 4 camadas livres |
| `vol_master` | `REAL` | `NOT NULL DEFAULT 0.85` | Volume Master |
| `vol_music` | `REAL` | `NOT NULL DEFAULT 0.75` | Volume Música |
| `vol_ambience` | `REAL` | `NOT NULL DEFAULT 0.75` | Volume Ambiente |
| `vol_sfx` | `REAL` | `NOT NULL DEFAULT 0.85` | Volume SFX |
| `stinger_asset_id` | `TEXT` | `NULL` | Stinger configurado |
| `is_paused` | `BOOLEAN` | `NOT NULL DEFAULT 0` | Pausa global |
| `is_panic_muted` | `BOOLEAN` | `NOT NULL DEFAULT 0` | Panic Mute ativo |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp do último sync |

### 3.4 `crew_members` (`Tripulante` — DP9 / F2)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `id` | `TEXT` | `PK` | UUID do tripulante |
| `campaign_id` | `TEXT` | `FK -> campaigns.id ON DELETE CASCADE` | Campanha |
| `name` | `TEXT` | `NOT NULL` | Nome do personagem |
| `role_class` | `TEXT` | `NOT NULL DEFAULT ''` | Classe (ex.: Marine, Android, Scientist, Teamster) |
| `health` | `INTEGER` | `NOT NULL DEFAULT 10` | Health atual |
| `health_max` | `INTEGER` | `NOT NULL DEFAULT 10` | Health máximo |
| `wounds` | `INTEGER` | `NOT NULL DEFAULT 0` | Ferimentos atuais |
| `wounds_max` | `INTEGER` | `NOT NULL DEFAULT 2` | Ferimentos máximos |
| `stress` | `INTEGER` | `NOT NULL DEFAULT 2 CHECK (stress >= 2)` | Stress atual (mínimo 2 em Mothership) |
| `conditions_json` | `TEXT` | `NOT NULL DEFAULT '[]'` | JSON array de tags livres (ex.: `["Sangrando", "Sem O2"]`) |
| `last_panic_result` | `TEXT` | `NOT NULL DEFAULT ''` | Texto do último resultado de Pânico |
| `sort_order` | `INTEGER` | `NOT NULL DEFAULT 0` | Ordem de exibição |
| `updated_at` | `DATETIME` | `NOT NULL` | Última atualização |

### 3.5 `creatures` (`Criatura` — Bestiário Global — F3)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `id` | `TEXT` | `PK` | UUID da criatura |
| `name` | `TEXT` | `NOT NULL` | Nome da criatura |
| `creature_type` | `TEXT` | `NOT NULL DEFAULT ''` | Tipo/categoria (ex.: Xenomorfo, Sintético, Parasita) |
| `combat` | `INTEGER` | `NOT NULL DEFAULT 0` | Atributo Combat |
| `instinct` | `INTEGER` | `NOT NULL DEFAULT 0` | Atributo Instinct |
| `health_max` | `INTEGER` | `NOT NULL DEFAULT 10` | Health por ferimento |
| `wounds_max` | `INTEGER` | `NOT NULL DEFAULT 1` | Total de Wounds |
| `damage` | `TEXT` | `NOT NULL DEFAULT ''` | Expressão de dano (ex.: `"2d10 Garras"`) |
| `tactical_behavior` | `TEXT` | `NOT NULL DEFAULT ''` | Comportamento tático |
| `notes` | `TEXT` | `NOT NULL DEFAULT ''` | Notas adicionais |
| `updated_at` | `DATETIME` | `NOT NULL` | Última atualização |

### 3.6 `session_notes` (`NotaSessao` — F1)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `id` | `TEXT` | `PK` | UUID da nota |
| `campaign_id` | `TEXT` | `FK -> campaigns.id ON DELETE CASCADE` | Campanha |
| `title` | `TEXT` | `NOT NULL` | Título da sessão (ex.: `"Sessão 01 — Estação Greta"`) |
| `content` | `TEXT` | `NOT NULL DEFAULT ''` | Texto livre / Markdown (autosave ≤ 2 s) |
| `is_current` | `BOOLEAN` | `NOT NULL DEFAULT 1` | Sessão atual em edição |
| `created_at` | `DATETIME` | `NOT NULL` | Criação |
| `updated_at` | `DATETIME` | `NOT NULL` | Último autosave |

### 3.7 `favorites` (`Favorito` — suporte a B1 e C2)
| Coluna | Tipo SQLite | Constraints | Descrição |
|---|---|---|---|
| `target_type` | `TEXT` | `PK (composta)` | `environment \| sfx` |
| `target_id` | `TEXT` | `PK (composta)` | ID do `Ambiente` ou `AudioAsset` no `library.yaml` |
| `created_at` | `DATETIME` | `NOT NULL` | Data em que foi favoritado |
