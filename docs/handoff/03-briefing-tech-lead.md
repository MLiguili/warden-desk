# Briefing PM → Tech Lead — Warden Desk (Handoff M0 → M1/M2/M3)

| Campo | Valor |
|---|---|
| **De / Para** | PM Sênior → Tech Lead |
| **Status da M0** | ✅ 100% Concluída (Arquitetura, Design e Discovery/POCs 1–3 fechados e sincronizados) |
| **Fontes da verdade** | [PRD v2](../PRD-v2-warden-desk.md) · [Arquitetura Overview](../architecture/overview.md) · [Contrato de API](../architecture/api-contract.md) · [Modelo de Dados](../architecture/data-model.md) · [ADRs 001–008](../architecture/adr/) · [Design System](../design/design-system.md) · [Protótipo Hi-Fi](../design/prototype/cockpit.html) · [Discovery Resumo](../discovery/00-resumo-executivo.md) |
| **Pasta de entrega do plano** | `docs/engineering/` |

---

## 1. Contexto e Objetivo do Tech Lead

A M0 validou a visão de produto, a UX/UI (*Mothership Companion Dark* + interação SoundTale), a arquitetura (FastAPI + SQLite + Vanilla JS ESM sem build + Web Audio API híbrida) e o spike DSP no Chromium. O esqueleto do repositório já existe em `app/`, `web/` e `tests/` (passando `uv run pytest` e `uv run ruff check`).

**Sua missão como Tech Lead:**
1. Transformar **M1, M2 e M3** em um **plano de tarefas técnicas atômicas** (estilo GitHub Issues), priorizando **fatias verticais funcionais** — som real tocando na M1 o quanto antes.
2. Definir **padrões de código, testes, Definition of Ready (DoR) e Definition of Done (DoD)** enxutos (contexto: 1 dev + IA nas horas vagas).
3. Garantir que os **ajustes críticos vindos de Discovery e da sincronia final** (seção 2 abaixo) entrem desde a primeira fatia da M1, sem retrabalho.
4. Conduzir a execução e validar os critérios de aceite do PRD v2 antes de encerrar cada Milestone.

---

## 2. Ajustes Obrigatórios Consolidados na M0 (Incorporar na M1/M2)

Estes pontos emergiram da frente de **Discovery & POCs** e do cruzamento final Arquitetura ↔ Design. **Não são opcionais:**

### 2.1 Proteções de Runtime no Motor Web Audio (`ADR-003`)
1. **Sample rate explícito:** inicializar `new AudioContext({ sampleRate: 48000 })` (com fallback seguro) para evitar resampling 48 → 44,1 kHz que desalinha *pre-skip* do OGG Opus e gera cliques em loops.
2. **Proteção contra `NotSupportedError` em crossfades rápidos:** nunca chamar `setValueCurveAtTime` sobre uma curva ainda ativa no mesmo `GainNode`. Criar wrapper `scheduleSafeCurve()` usando `cancelAndHoldAtTime(now)` + re-escala a partir de `gain.value`.
3. **Regra única de `createMediaElementSource()`:** instanciar os 2 `<audio>` (Decks A e B) **uma única vez no boot** e reutilizá-los trocando apenas `.src` (com limpeza de listeners).
4. **Memória e `onended`:** sempre desconectar nós descartáveis dentro de `onended` (nunca logo após `.stop()`), e **nunca evictar** do cache LRU um `AudioBuffer` enquanto `activeVoices > 0`.

### 2.2 Catálogo, API e Configurações (`ADR-005` / `api-contract.md`)
1. **Conformidade TASL (CC-BY 4.0):** adicionar em `CreditInfo` os campos opcionais `license_url: str | None = None`, `modified: bool = False`, `modification_note: str | None = None`.
2. **Ajuste fino de ganho:** adicionar `gain_db: float = 0.0` opcional em `AudioAssetDTO` e no `library.yaml` (aplicado no ganho do canal sem precisar re-encodar o arquivo).
3. **Configurações editáveis (`T7`):** adicionar `PATCH /api/config` (ou tabela de preferências no SQLite) para persistir `crossfade_seconds`, `combat_crossfade_seconds` e `stinger_duck_enabled` editados pelo modal `T7`, mantendo `WARDEN_AUDIO_DIR` somente leitura via `.env`.

### 2.3 Integração Front-end (`docs/design/` → `web/`)
1. Copiar `docs/design/tokens.css` para `web/css/tokens.css` (substituindo o esqueleto inicial).
2. Migrar `docs/design/prototype/cockpit.html` para `web/index.html` + `web/css/{tokens,base,layout,components}.css`, preservando os atributos `data-action`, `data-slot`, `data-overlay` e `body[data-mood="<zone_id>"]` / `body[data-combat="true"]`.
3. **Slugs padronizados em EN** em todo o código/API (`routine`, `mystery`, `hunt`, `panic`, `horror`, `tragedy`, `isolation`, `paranoia`, `silence`, `combat`; variantes `normal | emergency | no_power`); rótulos visíveis (`name`) em **PT-BR**.
4. **Eventos unificados no padrão `engine:*`:** `engine:lockChanged`, `engine:loadingProgress`, `engine:zoneChanged`, `engine:trackChanged`, `engine:crossfadeProgress`, `engine:sfxTriggered`, `engine:assetError` (e `engine:channelLevels` opcional).

### 2.4 Melhorias Empíricas da POC 3 em `scripts/prepare_audio.py` ([03-poc-pipeline-audio-real.md](../discovery/03-poc-pipeline-audio-real.md))
A POC 3 com 7 áudios reais expôs 4 lacunas práticas que devem entrar no início da M1:
- **P0 — `--trim-silence` (padrão ON para `sfx` e `stinger`):** usar `areverse,silenceremove=start_periods=1,areverse` para eliminar silêncios iniciais (ex.: `95,3 ms` observados) que violam NF1 (`< 50 ms`).
- **P0 — True Peak `-2.0 dBTP` e tratamento de SFX `< 3 s`:** baixar teto de True Peak no `loudnorm` (evita *overshoot* pós-`libopus`) e usar `apad=pad_dur=3` antes da medição em clipes curtos.
- **P1 — `-vn` no FFmpeg:** evita falha em MP3s com capa de álbum embutida.
- **P1 — `--loop-crossfade <seg>` seguro:** usar WAV PCM intermediário + 2 inputs separados com `asetpts=PTS-STARTPTS` (evita o deadlock de `atrim` + `acrossfade` no mesmo stream).
- **P1 — `ManifestDraftBuilder`:** importar sidecar `sources_metadata.json`, emitir `credit.license_url`, `credit.modified: true`, `credit.modification_note` e `gain_db: 0.0`, inferir `zone_id` via subpasta `music/<zona>/` e gravar o LUFS real pós-encode.

---

## 3. Escopo das Milestones (Fatias Verticais)

### Milestone 1 — M1: Som Contínuo (Alvo: 2 semanas)
**Objetivo:** Música (roda + combate) e Ambiente (variantes + intensidade + elementos + camadas) tocando áudio real a partir de `WARDEN_AUDIO_DIR/library.yaml`, com controles globais.
- **Backend:**
  - `CatalogService` (parser + validador `library.yaml`, reload, créditos) + `MediaService` (`GET /api/media/{asset_id}` com Range `206` e proteção contra *path traversal*).
  - Endpoints: `/api/config` (`GET`/`PATCH`), `/api/library*`, `/api/library/validation`, `/api/library/reload`, `/api/library/credits`.
  - Banco SQLite inicial (ADR-002) com `Campaign` padrão e tabela de `Favorite`.
- **Front-end + Motor de Áudio:**
  - Migração do protótipo hi-fi (`cockpit.html`) para `web/` + `web/css/tokens.css`.
  - `AudioEngine` (Grafo ADR-003 + proteções da seção 2.1): Decks A/B de música, equal-power crossfade, Modo Combate, Ambiente + Variantes + Intensidade + 5 Elementos + 4 Camadas, Mixer (3 canais + Master), Pausa (0,5 s), Panic Mute (≤ 100 ms / retomada 1 s), fluxo "Iniciar Sessão".
  - `ui/wheel.js` (spec `E4`: debounce 600 ms no arrasto, feedback de crossfade, trava de combate, zona vazia, tema dinâmico) + `ui/ambience.js` (catálogo drawer + variantes + elementos + camadas).
- **Critério de aceite M1:** abrir o app, clicar em "Iniciar Sessão", trocar de zona na roda com crossfade suave, ativar/sair do Modo Combate, trocar ambiente/variante, ligar elementos e camadas, testar Panic Mute — tudo com áudio OGG Opus real e 0 erros no console.

### Milestone 2 — M2: Sessão Sonora Completa (Alvo: 2 semanas)
**Objetivo:** Fechar 100% da experiência de áudio em sessão: SFX, Stinger, Presets de Cena, recuperação pós-F5 e Biblioteca/Créditos.
- **Backend:**
  - Endpoints `/api/presets*` (CRUD, duplicar, reordenar), `/api/session-state` (`GET`/`PUT`/`PATCH`), `/api/library/favorites/{target_type}/{target_id}`.
- **Front-end + Motor de Áudio:**
  - Pool de SFX (até 8 vozes, pré-carregado *pinned*, latência < 50 ms) + Stinger com ducking opcional (−6 dB / 2 s na música).
  - `ui/sfx.js` (grid ≥ 12 pads em 1366×768, filtros por categoria, busca instantânea, favoritos, feedback visual 220 ms).
  - `ui/presets.js` (abas no topo, marcador `●` modificado, aplicar preset completo em 1 clique / ≤ 4 s, atualizar com confirmação, criar/renomear/duplicar/reordenar/excluir).
  - Recuperação de estado após F5 (`Retomar Sessão` em < 3 s — NF6).
  - Modais `T6 Biblioteca & Créditos` (validação + lista CC-BY + copiar Markdown) e `T7 Configurações`.
  - **Validação H6 (Soak Test):** rodar 1 h acelerado com o kit real para validar NF5 (memória estável).
- **Critério de aceite M2:** sessão simulada de 30 min usando apenas o Warden Desk (presets, combate, SFX, reload de página no meio e retomada), com créditos CC-BY gerados corretamente.

### Milestone 3 — M3: Apoio do Warden & Sessão Piloto (Alvo: 1–2 semanas)
**Objetivo:** Painel lateral do Warden persistido + sessão piloto real de Mothership (≥ 3 h) + lista de melhorias da Fase 2.
- **Backend:**
  - Endpoints `/api/campaigns*`, `/api/crew*`, `/api/bestiary*`, `/api/notes*`.
- **Front-end:**
  - `ui/warden.js` (painel lateral recolhível):
    - Aba **Cena & História** (objetivo e ameaça sincronizados com o preset ativo + notas da sessão com autosave ≤ 2 s e indicador `SALVANDO/SALVO`).
    - Aba **Tripulação** (DP9: Health/Max, Wounds/Max, Stress mín. 2, condições livres inline, último resultado de Pânico, steppers `+`/`−` sem modal).
    - Aba **Bestiário** (CRUD + busca; nasce vazio por direitos autorais).
- **QA & Piloto:**
  - Checklist de validação contra as 5 métricas de sucesso do PRD §8.
  - Sessão piloto real (≥ 3 h) e registro do backlog priorizado da Fase 2.

---

## 4. Padrões Técnicos e Qualidade (Obrigatórios)

- **Python (FastAPI):**
  - Funções e classes sempre documentadas com **docstrings** em PT-BR; código modularizado por responsabilidade (`api/`, `models/`, `services/`).
  - `uv run ruff check` e `uv run ruff format --check` sem erros.
  - `uv run pytest` cobrindo toda nova rota REST (casos felizes + erros principais, ex.: path traversal `400/403`, asset ausente `404`, validação de `stress >= 2`).
- **Front-end (HTML/CSS/JS):**
  - **Zero etapa de build** (Vanilla ES Modules nativos).
  - Nenhum hex solto fora de `web/css/tokens.css`.
  - Nenhum arquivo de áudio commitado no Git (`.gitignore` já protege).
  - Testar visualmente em **1366×768** (zero scroll no Sound Manager) e **1920×1080**.
- **Fora de escopo (não construir no MVP):** atalhos de teclado (Fase 2 — só manter espaço visual no pad), blend contínuo de stems, LAN/WebSocket, Desktop packaging, login, conteúdo oficial de Mothership.

---

## 5. Entregáveis Esperados do Tech Lead (Antes do 1º Commit da M1)

| # | Arquivo | Conteúdo |
|---|---|---|
| **TL1** | `docs/engineering/backlog-m1-m3.md` | Quebra de M1, M2 e M3 em tarefas atômicas (ID, título, camada, dependências, critérios de aceite testáveis e estimativa P/M/G), organizadas em fatias verticais |
| **TL2** | `docs/engineering/padroes-e-dod.md` | Convenções de código Python/JS, estratégia de testes (pytest + checklist manual de áudio/UI), Definition of Ready (DoR) e Definition of Done (DoD) |

Assim que TL1 e TL2 forem aprovados pelo PM/Marcel, o Tech Lead conduz a execução da **M1 — Fatia 1**.
