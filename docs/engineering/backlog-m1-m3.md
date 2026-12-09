# Backlog Técnico M1–M3 — Warden Desk

> **Fonte da verdade:** [PRD v2](../PRD-v2-warden-desk.md) · [Briefing Tech Lead](../handoff/03-briefing-tech-lead.md) · [Contrato API](../architecture/api-contract.md) · [Modelo de Dados](../architecture/data-model.md)  
> **Organização:** Fatias verticais atômicas com dependências explícitas, estimativa (`P`/`M`/`G`) e critérios de aceite testáveis.

---

## Milestone 1 — M1: Som Contínuo

| ID | Fatia / Tarefa | Camada | Dep. | Est. | Status |
|---|---|---|---|---|---|
| **M1-01** | Infra & Preparação de Áudio (`scripts/prepare_audio.py`) | Scripts / Infra | — | M | [x] |
| **M1-02** | Backend M1 (SQLite/SQLModel, Config, Catálogo, Streaming seguro) | Backend | M1-01 | G | [x] |
| **M1-03** | Front-end Base (`tokens.css`, `base/layout/components.css`, `index.html`) | Front-end | — | M | [x] |
| **M1-04** | Motor Web Audio (`audio-engine/*` com proteções ADR-003) | Áudio / JS | M1-02 | G | [x] |
| **M1-05** | UI M1 (`wheel.js`, `ambience.js`, `topbar.js`, `main.js`) | Front-end | M1-03, M1-04 | G | [x] |

### Detalhamento & Critérios de Aceite — M1

- [x] **M1-01 — Infra & Preparação de Áudio (`scripts/prepare_audio.py`)**
  - **Escopo:** Aplicar melhorias P0/P1 da POC 3 (`--trim-silence` com dupla inversão, True Peak `-2.0 dBTP`, tratamento SFX `< 3 s` com `apad=pad_dur=3`, `-vn` em todos comandos FFmpeg, `--loop-crossfade` com WAV intermediário + 2 inputs, medição real pós-encode, `infer_zone_id`, `clean_title`, `ManifestDraftBuilder` com TASL CC-BY 4.0, `gain_db` e leitura de `sources_metadata.json`).
  - **Aceite:** Testes unitários em `tests/test_prepare_audio.py` 100% verdes cobrindo CLI, filtros FFmpeg e geração TASL do `library.yaml`.

- [x] **M1-02 — Backend M1 (SQLite/SQLModel, Config, CatalogService, MediaService)**
  - **Escopo:** Engine SQLite em modo WAL (`PRAGMA foreign_keys=ON`), tabelas SQLModel (`schema_meta`, `app_preferences`, `campaigns`, `favorites`, `scene_presets`, `session_state`, `crew_members`, `creatures`, `session_notes`), `CatalogService` (parser/validador `library.yaml`, reload, créditos TASL, `gain_db`, órfãos, fallback de ambientes), `MediaService` (`GET /api/media/{asset_id}` com Range `206` e proteção contra *path traversal* `400/403`), e rotas `/api/health`, `/api/config` (`GET`/`PATCH`), `/api/library*`.
  - **Aceite:** `tests/test_health.py` e `tests/test_library_and_media.py` verdes cobrindo happy path, Range `206`, `404` ausente e `400/403` path traversal.

- [x] **M1-03 — Front-end Base (`web/css/` + `web/index.html`)**
  - **Escopo:** Copiar `docs/design/tokens.css` para `web/css/tokens.css` e migrar `docs/design/prototype/cockpit.html` para `web/index.html` + `web/css/{base,layout,components}.css` preservando `data-action`, `data-slot`, `data-overlay`, `body[data-mood]`, slugs EN e rótulos PT-BR, sem build step e sem hex literais fora de `tokens.css`.
  - **Aceite:** Zero hex literais fora de `web/css/tokens.css`, layout sem scroll no Sound Manager em `1366×768` e `/` servido pelo FastAPI.

- [x] **M1-04 — Motor Web Audio (`web/js/audio-engine/`)**
  - **Escopo:** Grafo ADR-003 completo (`AudioContext({ sampleRate: 48000 })`, `scheduleSafeCurve()` com `cancelAndHoldAtTime`, reuso único de `createMediaElementSource()` em Decks A/B, cache LRU 256 MB sem eviction com `activeVoices > 0`, `.disconnect()` em `onended`, `DynamicsCompressorNode`, Pausa 0,5 s, Panic Mute ≤ 100 ms / retomada 1 s, eventos `engine:*`).
  - **Aceite:** Módulo ESM limpo carregando sem erros de sintaxe e expondo toda a API de controle para UI.

- [x] **M1-05 — UI M1 (`web/js/ui/` + `main.js`)**
  - **Escopo:** Conectar `ApiClient`, `StateStore`, `AudioEngine`, `ui/wheel.js` (spec E4: 9 zonas, debounce 600 ms, trava Combate, zona vazia, tema dinâmico), `ui/ambience.js` (catálogo drawer, variantes, intensidade, 5 elementos, 4 camadas), `ui/topbar.js` (Iniciar Sessão, Mixer, Pausa, Panic Mute) e `ui/toast.js`.
  - **Aceite:** Abrir app, clicar em "Iniciar Sessão", trocar zona/combate/ambiente/variante/elementos/camadas e Panic Mute com áudio real e 0 erros no console.

---

## Milestone 2 — M2: Sessão Sonora Completa

| ID | Fatia / Tarefa | Camada | Dep. | Est. | Status |
|---|---|---|---|---|---|
| **M2-01** | Backend M2 (Presets, SessionState, Favoritos) | Backend | M1-02 | M | [ ] |
| **M2-02** | Audio + UI M2 (SFX/Stinger, Presets, Pós-F5, Modais T6/T7) | Áudio / Front-end | M1-05, M2-01 | G | [ ] |

### Detalhamento & Critérios de Aceite — M2

- [ ] **M2-01 — Backend M2 (`/api/presets*`, `/api/session-state`, `/api/library/favorites`)**
  - **Escopo:** CRUD + duplicação + reordenação de Presets de Cena; `GET`/`PUT`/`PATCH /api/session-state` com incremento monotônico de `version`; `PUT /api/library/favorites/{target_type}/{target_id}`.
  - **Aceite:** `tests/test_m2_session_presets.py` verde cobrindo CRUD, ordenação, `404`, incremento de `version` e favoritos refletidos em `/api/library/*`.

- [ ] **M2-02 — Audio + UI M2 (SFX/Stinger, Presets, Recuperação pós-F5, Modais T6/T7)**
  - **Escopo:** Pool de SFX (8 vozes, *pinned*, `< 50 ms`) + Stinger com ducking opcional (`-6 dB / 2 s`), `ui/sfx.js` (filtros, busca, favoritos, flash `220 ms`), `ui/presets.js` (abas no topo, marcador `●`, aplicar em 1 clique, atualizar com confirmação, menu de ações), sync de `SessionState` (debounce 500 ms + `pagehide` keepalive + `Retomar Sessão` `< 3 s` pós-F5), e `ui/modals.js` (T6 Biblioteca/Créditos/Revalidar + T7 Configurações persistidas via `PATCH /api/config`).
  - **Aceite:** Fluxo completo de sessão sonora funcionando ponta a ponta com recuperação pós-F5 e créditos TASL copiáveis em Markdown.

---

## Milestone 3 — M3: Apoio do Warden & Sessão Piloto

| ID | Fatia / Tarefa | Camada | Dep. | Est. | Status |
|---|---|---|---|---|---|
| **M3-01** | Backend M3 (Campanhas, Tripulação DP9, Bestiário, Notas) | Backend | M1-02 | M | [ ] |
| **M3-02** | UI M3 (`ui/warden.js`: Painel recolhível, Cena/Notas, Tripulação, Bestiário) | Front-end | M2-02, M3-01 | G | [ ] |

### Detalhamento & Critérios de Aceite — M3

- [ ] **M3-01 — Backend M3 (`/api/campaigns*`, `/api/crew*`, `/api/bestiary*`, `/api/notes*`)**
  - **Escopo:** Endpoints REST para Campanhas, Tripulação (validação DP9 `stress >= 2`), Bestiário global (nasce vazio, busca `?q=`) e Notas de sessão.
  - **Aceite:** `tests/test_m3_warden.py` verde cobrindo CRUD, busca, `404` e `422` para `stress < 2`.

- [ ] **M3-02 — UI M3 (`web/js/ui/warden.js`)**
  - **Escopo:** Painel lateral recolhível (`WARDEN ▸` / `◂ WARDEN`); Aba Cena & História (Objetivo/Ameaça sincronizados com preset + Notas com autosave `≤ 2 s` e badge `SALVANDO/SALVO/ERRO`); Aba Tripulação (cápsulas Mothership, steppers `+`/`−` sem modal, condições inline, último resultado de Pânico); Aba Bestiário (estado vazio, busca e CRUD inline).
  - **Aceite:** Todas as ações do painel persistem no SQLite e sobrevivem a F5 sem interromper o áudio.
