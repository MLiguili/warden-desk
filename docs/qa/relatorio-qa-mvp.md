# Relatório de QA — Warden Desk MVP (M1–M3)

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk — Sound Manager & Mothership Cockpit |
| **Branch avaliada** | `feat/mvp-m1-m3` |
| **Data da auditoria** | 2026-12-09 |
| **Ambiente de teste** | Windows · Python 3.12.10 (`uv`) · Chromium 145.0.7632.6 (Playwright) |
| **Fontes de áudio testadas** | Kit real POC (`C:\Audio\warden-poc-kit\processed`), pasta inexistente, pasta vazia e kit completo temporário com asset ausente e *path traversal* |
| **Critérios de aceite** | `docs/PRD-v2-warden-desk.md` (§4, §5, §8) · `docs/design/estados.md` · `docs/design/spec-roda-mood.md` · `docs/architecture/api-contract.md` · `docs/engineering/backlog-m1-m3.md` · `docs/engineering/padroes-e-dod.md` |

---

## 1. Veredito de Release

> **VEREDITO: `REPROVADO (requer correção antes do merge na main)`**

### Justificativa Objetiva
O MVP apresenta uma arquitetura limpa, sólida na camada de backend (`17/17` testes `pytest` verdes, `0` erros de `ruff check`/`ruff format`, streaming HTTP `206` funcional, proteção contra *path traversal* via YAML/API, zero cores hex literais fora de `web/css/tokens.css`, zero scroll no Sound Manager em `1366×768` e `1920×1080`, contraste WCAG AA ≥ 4.5:1 em todos os controles visíveis e recuperação pós-F5 em `71,3 ms`).

Contudo, a bateria E2E em navegador real e os testes de casos de borda revelaram **1 bug bloqueador (P0)** — exceção não tratada de Web Audio (`NotSupportedError`) no canal de camadas em `ambience-mixer.js` — e **4 bugs altos (P1)** que afetam diretamente critérios de aceite do PRD v2 (condição inline invisível na aba Tripulação, alvos de clique `< 32 px` violando NF7, ausência de *clamp* ao reduzir `health_max`/`wounds_max` em `PATCH /api/crew/{id}` e toasts cobrindo/interceptando cliques no botão `STINGER`). Recomenda-se corrigir o P0 e os P1s antes do merge na `main` e da sessão piloto.

---

## 2. Matriz de Cobertura

### 2.1 Bloco A — Sanidade, Automação, Segurança e API

| Item | Escopo Testado | Status | Observações / Evidência |
|---|---|---|---|
| **A.1.1 Testes unitários/integração** | `uv run pytest -v` | `PASS` | `17 passed` em `2.50s` (`test_health`, `test_library_and_media`, `test_m2_session_presets`, `test_m3_warden`, `test_prepare_audio`). |
| **A.1.2 Lint & Formatação** | `uv run ruff check .` e `uv run ruff format --check .` | `PASS` | `All checks passed!`; `26 files already formatted`. |
| **A.1.3 Auditoria DoD (CSS/Git)** | Hex literais fora de `tokens.css` e arquivos proibidos no Git | `PASS` | `0` ocorrências hex literais fora de `web/css/tokens.css`; `0` arquivos `.ogg/.mp3/.wav/.mp4/.env/.db` rastreados em `git ls-files`. |
| **A.2.1 Boot com kit real (POC)** | `WARDEN_AUDIO_DIR=C:\Audio\warden-poc-kit\processed` (`warden-desk --no-browser`) | `PASS` | `/api/health`: `audio_dir_ok: true`, `db_ok: true`. `7` assets carregados, `7` warnings `MISSING_CREDIT` esperados (`TODO`). |
| **A.2.2 Boot com pasta inexistente e pasta vazia** | Diretório inexistente e diretório vazio sem `library.yaml` | `PASS` | Servidor inicia sem crash (`200 OK` em `/` e `/api/health`); reporta `audio_dir_ok: false` e warnings `AUDIO_DIR_MISSING`/`MANIFEST_MISSING`. |
| **A.2.3 Asset no YAML ausente no disco** | `sfx_missing_alarm` -> `sfx/alarm_prox_missing.ogg` + `sfx_traversal_test` -> `../../README.md` | `PASS` | `/api/library/validation` lista `MISSING_FILE` e `PATH_TRAVERSAL`; `/api/media/sfx_missing_alarm` retorna `404`; `/api/media/sfx_traversal_test` retorna `403`. |
| **A.3.1 Streaming `/api/media/{id}`** | `Range: bytes=0-1023`, `200` com `ETag`, `404`, *path traversal* na URL | `PASS` | `206 Partial Content` com `Content-Range: bytes 0-1023/1193431`, `Accept-Ranges: bytes` e `1024` bytes; `..%2F..%2FREADME.md` e `..\..\windows\win.ini` retornam `400 INVALID_ASSET_ID`; `../../etc/passwd` retorna `404`. |
| **A.3.2 Config (`GET`/`PATCH /api/config`)** | Persistência de crossfade/ducking e validação de limites | `PASS` | `2.4s`, `0.9s`, `stinger_duck_enabled: false` persistidos; valores fora da faixa (`1.0`, `2.0`) retornam `422`. |
| **A.3.3 Presets & SessionState** | CRUD, duplicate, reorder, `404`, `PUT`/`PATCH` com versão monotônica | `PASS` | `POST` (`201`), `PUT` (`200`), `duplicate` (`201`), `PATCH /reorder` (`200`), `DELETE` (`204`), `404` com envelope `{detail: {code, message}}`; `session-state.version` incrementou `1 -> 2 -> 3`. |
| **A.3.4 Tripulação (`/api/crew`)** | Regra DP9 `stress >= 2` e limites de `health`/`wounds` | `PARCIAL` | `stress=1` no `POST`/`PATCH` e `health=-1` retornam `422`; `health > health_max` no `POST`/`PATCH` com `health` explícito é limitado (`clamped`). **Falha (BUG-04):** `PATCH` reduzindo apenas `health_max` não limita `health` atual. |
| **A.3.5 Bestiário (`/api/bestiary`) & Notas (`/api/notes`)** | Estado vazio inicial, CRUD e busca `?q=` | `PASS` | `/api/bestiary` nasce `[]` em DB limpo; busca `?q=dutos`, atualização e exclusão funcionam; `404` após exclusão. |
| **A.3.6 Favoritos (`/api/library/favorites`)** | Marcar/desmarcar SFX e refletir em `/api/library/sfx?favorite=true` | `PASS` | `200 OK` e persistência confirmada. |

### 2.2 Bloco B — Testes E2E no Navegador Real (Chromium 145)

| Item | Fluxo Testado | Status | Observações / Evidência |
|---|---|---|---|
| **B1. Boot & Autoplay** | Estado inicial bloqueado (`INICIAR SESSÃO`), clique na roda bloqueada, destrave | `PASS` | `data-audio="locked"`, banner visível, opacidade `0.72`; toast orienta clicar em `INICIAR SESSÃO`; destrave muda para `data-audio="ready"` e `ÁUDIO ATIVO`. |
| **B2. Roda de Mood & Combate** | Clique simples, arrasto + debounce `600 ms`, trocas rápidas `150 ms`, zona vazia, Modo Combate | `PASS` | Pendente exibe `PARANOIA ▸ MISTÉRIO` + borda tracejada; confirma após `600 ms` parado sem `mouseup`; zero erros em trocas rápidas de música; zona vazia (`TRAGÉDIA`) mantém trilha atual e exibe toast âmbar; Combate trava roda (`pointer-events: all` no overlay), aplica tema `#ff3344` e retorna à zona anterior ao sair. |
| **B3. Ambiente, Variantes, Elementos & Camadas** | Drawer T2, Topbar/Panic acessíveis, variantes desabilitadas, intensidade, 5 elementos, slots 1–4 | `FAIL` | Drawer mantém `#btnPanic` visível e clicável (`elementFromPoint` = `panicLabel`); variante ausente (`SEM ENERGIA` na Estação Orbital) fica `disabled`; **Falha P0 (BUG-01):** ajustar volume de camada logo após ligá-la lança `NotSupportedError` (`pageerror`). |
| **B4. SFX, Stinger & Controles Globais** | Múltiplos SFX, filtros/busca/favorito pós-F5, Stinger (ducking), Mixer, Pausa e Panic Mute | `PARCIAL` | Filtros, busca, persistência de `★` após F5, Stinger (`DUCK −6DB`), Mixer, Pausa e Panic Mute funcionaram; **Falha P1 (BUG-05):** toasts no canto inferior esquerdo sobrepõem o botão `STINGER`. |
| **B5. Presets & Recuperação Pós-F5** | Criar, marcador `●`, aplicar 1 clique, atualizar c/ confirmação, renomear, duplicar, reordenar, excluir, reload F5 | `PASS` | Marcador `●` + `ATUALIZAR PRESET` + modal `#confirmPresetModal` funcionais; pós-F5 restaura em `71,3 ms` (`< 3 s`) com banner `RETOMAR SESSÃO`, preset, mood, ambiente, volumes, notas, tripulação e favoritos preservados (ver `BUG-06` P2 no texto do banner). |
| **B6. Painel do Warden (M3)** | Cena/Notas (autosave `≤ 2 s`), Tripulação DP9 (`+`/`−`, `stress >= 2`, condições, Pânico), Bestiário, recolher/expandir | `FAIL` | Autosave (`● SALVANDO...` → `● SALVO`) em `~1 s` e persistido pós-F5; `stress` não baixa de `2`; Bestiário inicia vazio, cria/busca/edita/exclui. **Falha P1 (BUG-02):** adicionar condição inline (`Enter`) em Tripulação não renderiza na UI enquanto o foco está no card; **BUG-07** quebra de linha em `STRESS (MÍN 2)` e `.crew-class`. |
| **B7. Modais T6 e T7** | Validação E4, `REVALIDAR`, créditos CC-BY Markdown, `COPIAR CRÉDITOS`, `T7` persistido pós-F5 | `PARCIAL` | Modal `T6` mostra `ERROS: 2`, `COPIAR CRÉDITOS (MD)` copia `3024` chars com tabela TASL CC-BY 4.0, `REVALIDAR` atualiza após restaurar arquivo no disco (`2 -> 1` erros); `T7` persiste `2.5s`, `0.8s` e `duck: false` após F5. **BUG-09 (P2):** warnings e órfãos não são detalhados no modal `T6`. |

### 2.3 Bloco C — Checklist dos 11 Estados Obrigatórios (`docs/design/estados.md`)

| # | Estado | Status | Observações |
|---|---|---|---|
| **1** | **Áudio bloqueado** | `PASS` | Banner branco no topo, botão `INICIAR SESSÃO`, `.sound-manager` em opacidade `0.72`, toast ao clicar em controles bloqueados. |
| **2** | **Carregando biblioteca / asset** | `PARCIAL` | Barra de `3 px` na base da Topbar e texto `CARREGANDO XX%` implementados; falta o spinner geométrico na pílula e o tooltip/subtexto com o nome do arquivo decodificado previstos em `estados.md`. |
| **3** | **Asset ausente / corrompido** | `PASS` | Badge âmbar no botão `BIBLIOTECA (2)`, toast inicial não bloqueante, pads indisponíveis marcados com `!` e borda âmbar, status de erro no modal T6 e `REVALIDAR` funcional. |
| **4** | **Zona sem faixas** | `PASS` | Rótulos atenuados (`opacity: 0.42` / `.is-empty`), música anterior mantida sem corte, puck retorna à zona ativa e toast âmbar exibido. |
| **5** | **Crossfade em andamento** | `PARCIAL` | Na Roda de Mood: barra `3 px` + `TRANSITANDO XX%` funcionam fielmente. No módulo Ambiente (`ambience-mixer.js:161`), apenas emite evento final `progress: 1, active: false` sem animação contínua. |
| **6** | **Pausado** | `PASS` | Botão muda para branco sólido `RETOMAR`, pílula Topbar âmbar `PAUSADO`, `.sound-manager` em `opacity: 0.72`. (P2: ícone SVG dentro de `#btnPause` continua `❚❚` em vez de alternar para `▶`). |
| **7** | **Panic Mute ativo** | `PASS` | Máximo destaque visual: botão `#btnPanic` vermelho sólido `#ff3344` (`MUTADO · RETOMAR`), borda superior vermelha de `3 px` na Topbar e banner vermelho de emergência. (P2: texto diz `0 dB` no lugar de `−∞ dB`). |
| **8** | **Combate ativo** | `PASS` | Tema `--accent-mood` vermelho `#ff3344`, overlay `COMBATE ATIVO` + `Retorna a: <ZONA>`, roda bloqueada, botão sólido `SAIR DO COMBATE (<ZONA>)`, retorno à zona anterior ao sair. |
| **9** | **Preset modificado (não salvo)** | `PASS` | Marcador âmbar `●` na aba ativa, botão `ATUALIZAR PRESET` visível, troca para outra aba em 1 clique sem modal e confirmação leve (`#confirmPresetModal`) ao atualizar. |
| **10** | **Recuperando sessão ("Retomar Sessão")** | `PARCIAL` | Restaura estado visual em `71,3 ms` pós-F5 com banner âmbar e CTA `RETOMAR SESSÃO`. (P2 `BUG-06`: exibe slug em inglês `ROUTINE` no texto do banner). |
| **11** | **Salvando / Salvo (autosave)** | `PASS` | Transição automática `● SALVANDO...` (âmbar) → `● SALVO` (verde) em `~1 s` (`≤ 2 s`) sem interromper digitação. |

### 2.4 Resoluções, Scroll, Contraste e Ergonomia

| Configuração | Viewport (`scrollW×scrollH`) | Sound Manager (`scrollW×scrollH`) | Zero Scroll (`1366×768`) | Textos Cortados | Contraste `< 4.5:1` | Alvos `< 32 px` |
|---|---|---|---|---|---|---|
| **`1366×768` · Warden Aberto** | `1366×768` (`0` overflow) | `1022×686` (`0` overflow) | `PASS` | `0` | `0` | `24` alvos (**FAIL NF7**) |
| **`1366×768` · Warden Recolhido** | `1366×768` (`0` overflow) | `1326×686` (`0` overflow) | `PASS` | `0` | `0` | `24` alvos (**FAIL NF7**) |
| **`1920×1080` · Warden Aberto** | `1920×1080` (`0` overflow) | `1500×998` (`0` overflow) | `PASS` | `0` | `0` | `24` alvos (**FAIL NF7**) |
| **`1920×1080` · Warden Recolhido** | `1920×1080` (`0` overflow) | `1880×998` (`0` overflow) | `PASS` | `0` | `0` | `24` alvos (**FAIL NF7**) |

---

## 3. Lista de Bugs Encontrados

### Severidade P0 — Bloqueador

#### `BUG-01` — Exceção `NotSupportedError` não tratada ao ajustar volume de camada durante fade-in
- **Passos para reproduzir:**
  1. Clicar em `INICIAR SESSÃO` para destravar o `AudioContext`.
  2. No módulo `AMBIENTE & CAMADAS`, clicar em `+ ADICIONAR CAMADA (SLOT 2)` e selecionar uma camada (inicia fade-in de `0,5 s` via `setValueCurveAtTime`).
  3. Antes de `0,5 s` (ou imediatamente após adicionar), arrastar o slider de volume dessa camada (`.layer-vol-slider`).
- **Esperado:** O ganho da camada transita suavemente para o novo volume sem erros no console/página.
- **Obtido:** O navegador lança duas exceções `pageerror` não capturadas porque `setTargetAtTime` sobrepõe a curva `setValueCurveAtTime` ativa de `0,5 s`.
- **Arquivo/rota provável:** `web/js/audio-engine/ambience-mixer.js` (linha `231`, método `syncLayers()`), que chama `running.gain.gain.setTargetAtTime(level, this.ctx.currentTime, 0.04)` sem cancelar antes com `cancelAndHoldAtTime` / `cancelScheduledValues` (ou usar helper seguro em `dsp-utils.js`).
- **Evidência (log real do Chromium):**
  ```text
  pageerror: Failed to execute 'setTargetAtTime' on 'AudioParam': setTargetAtTime(0.4, 8.610666666666667, 0.04) overlaps setValueCurveAtTime(..., 8.530666666666667, 0.5)
  pageerror: Failed to execute 'setTargetAtTime' on 'AudioParam': setTargetAtTime(0.4, 8.621333333333334, 0.04) overlaps setValueCurveAtTime(..., 8.530666666666667, 0.5)
  ```

---

### Severidade P1 — Alto

#### `BUG-02` — Condição inline adicionada em Tripulação não aparece na tela após `Enter`
- **Passos para reproduzir:**
  1. Abrir a aba `TRIPULAÇÃO` no Painel do Warden e cadastrar um tripulante.
  2. Clicar no campo `+ condição (Enter)` dentro do card do tripulante, digitar `"Sangrando"` e pressionar `Enter`.
- **Esperado:** A pílula `SANGRANDO ×` aparece imediatamente no card do tripulante, mantendo a usabilidade fluida sem modal.
- **Obtido:** O input é limpo e o `PATCH /api/crew/{id}` persiste no SQLite, porém **nenhuma pílula aparece na interface** (`cond_count_while_focused: 0` e `cond_count_after_blur: 0`). A condição só passa a aparecer após recarregar a página (`F5`) ou forçar outro re-render com foco fora da lista.
- **Arquivo/rota provável:** `web/js/ui/warden.js` (linhas `249–251` e `351–358`). A guarda `if (document.activeElement && this.crewList.contains(document.activeElement)) return;` em `_renderCrewList()` aborta o re-render disparado pelo `applyPatch({ conditions: nextConds })` porque o foco permanece dentro do `<input data-add-cond>` em `this.crewList`.
- **Evidência:** Captura `08_warden_crew_1366.png` (card da tripulante *Ripley* sem a tag `SANGRANDO` após Enter) vs. `crew_after_f5` após `F5` exibindo `SANGRANDO ×`.

#### `BUG-03` — 24 controles de sessão com alvo de clique menor que `32 px` (violação de NF7)
- **Passos para reproduzir:**
  1. Abrir o app em `1366×768` ou `1920×1080`, adicionar 2 camadas livres e inspecionar `getBoundingClientRect()` dos controles visíveis do Sound Manager e barra de presets.
- **Esperado (`PRD §5 NF7` e `padroes-e-dod.md §1.2`):** Alvos de clique `≥ 32 px` nos controles de sessão.
- **Obtido:** Diversos controles interativos frequentes em sessão têm largura e/ou altura inferiores a `32 px`:
  - `.fav-star` (`★` nos pads SFX): **`14 × 12 px`** (risco alto de disparar o pad SFX acidentalmente ao tentar favoritar);
  - `.layer-remove` (`×` nas camadas): **`24 × 24 px`**;
  - `.layer-toggle` (`ON`/`OFF` nas camadas): **`28 × 24 px`** / **`34 × 24 px`**;
  - `#btnPresetActions` (`⋮`): **`26.6 × 28 px`**;
  - `.btn--sm` (`+ PRESET`, `WARDEN ▸`, `TROCAR AMBIENTE ▸`): altura **`28 px`**;
  - `.chip` (`TODOS`, `★ FAV`, `NAVE`, `ALERTA`, `CRIATURA`, `HUMANO`, `AMBIENTE`): altura **`28 px`**;
  - `#sfxSearch`: altura **`28 px`**.
- **Arquivo/rota provável:** `web/css/components.css` (`.btn--sm` linha 48, `.layer-toggle` linha 570, `.layer-remove` linha 600, `.chip` linha 635, `.search-input` linha 660, `.fav-star` linha 755).
- **Evidência:** Auditoria DOM automatizada em `1366×768` e `1920×1080` (`smallTargetsCount: 24`).

#### `BUG-04` — `PATCH /api/crew/{crew_id}` reduzindo `health_max` / `wounds_max` deixa `health > health_max`
- **Passos para reproduzir:**
  1. Criar tripulante via `POST /api/crew` com `health=10, health_max=10, wounds=2, wounds_max=2, stress=2`.
  2. Enviar `PATCH /api/crew/{id}` com payload `{"health_max": 5}` (sem enviar `health`).
- **Esperado:** `health` deve ser ajustado (*clamped*) para `<= health_max` (`5`), preservando invariante `0 <= health <= health_max` (o mesmo para `wounds <= wounds_max`).
- **Obtido:** A API retorna `200 OK` com `{"health": 10, "health_max": 5}` (`clamped: false`).
- **Arquivo/rota provável:** `app/api/warden.py` (linhas `249–256`, função `patch_crew_member()`), que só executa `min(row.health_max, ...)` dentro de `if "health" in data`.
- **Evidência:** Resposta HTTP observada no Cenário 1: `{"health": 10, "health_max": 5, "clamped": false}`.

#### `BUG-05` — Toasts no canto inferior esquerdo sobrepõem e interceptam cliques no botão `STINGER`
- **Passos para reproduzir:**
  1. Abrir o app em `1366×768` (com asset ausente ou após trocar ambiente/adicionar tripulante/destravar áudio).
  2. Observar a pilha de toasts durante os `4 s` em que permanece visível.
- **Esperado:** Notificações não bloqueantes não devem ocultar nem impedir cliques em controles principais de sessão (como o botão dedicado `STINGER`).
- **Obtido:** `.toast-stack` em `left: 14px; bottom: 14px` sobrepõe diretamente o botão `#btnStinger`. Como `.toast` possui `pointer-events: auto`, cliques na metade esquerda do `STINGER` durante o toast atingem o toast e não disparam o Stinger.
- **Arquivo/rota provável:** `web/css/components.css` (linhas `1314–1328`, `.toast-stack` e `.toast`).
- **Evidência:** Capturas `01_boot_locked_1366.png`, `02_active_1366_warden_open.png`, `03_combat_1366.png`, `05_paused_1366.png`, `07_post_f5_resume_1366.png`.

---

### Severidade P2 — Baixo / Polimento

#### `BUG-06` — Banner de recuperação pós-F5 exibe slug técnico em inglês (`ROUTINE`)
- **Passos para reproduzir:** Selecionar a zona *Rotina*, criar/selecionar um preset, pressionar `F5` e ler o banner de recuperação no topo.
- **Esperado (`padroes-e-dod.md §1.2`):** Rótulos exibidos ao usuário em PT-BR (`ROTINA`).
- **Obtido:** Exibe `SESSÃO ANTERIOR RESTAURADA (01. Doca QA · ROUTINE) — CLIQUE PARA RETOMAR O ÁUDIO.`
- **Arquivo/rota provável:** `web/js/ui/topbar.js` (linha `189`, usando `session.mood_zone_id.toUpperCase()` em vez de buscar `zone.name` em `library.zones`).
- **Evidência:** Captura `07_post_f5_resume_1366.png`.

#### `BUG-07` — Quebra de linha em `STRESS (MÍN 2)` e badge `.crew-class` no Painel do Warden em `1366×768`
- **Passos para reproduzir:** Em `1366×768`, abrir `TRIPULAÇÃO` (com 1 card) ou `BESTIÁRIO` (criatura com tipo `"Apex Alien"`).
- **Esperado:** Os 3 blocos de status (`HEALTH`, `WOUNDS`, `STRESS`) permanecem alinhados horizontalmente e badges não quebram de forma assimétrica.
- **Obtido:** `STRESS (MÍN 2)` quebra em 2 linhas (`STRESS (MÍN` / `2)`), empurrando a cápsula `2 / 2` e os botões `−`/`+` para baixo em relação a `HEALTH` e `WOUNDS`. No Bestiário, `APEX ALIEN` quebra em 2 linhas dentro da pílula.
- **Arquivo/rota provável:** `web/js/ui/warden.js` (linha `299`) e `web/css/components.css` (`.stat-unit-label`, `.crew-class`).
- **Evidência:** Capturas `08_warden_crew_1366.png` e `09_warden_bestiary_1366.png`.

#### `BUG-08` — Puck central da Roda de Mood sobrepõe o texto `SILÊNCIO`
- **Passos para reproduzir:** Deixar a Roda de Mood na zona central `SILÊNCIO`.
- **Esperado:** Rótulo `SILÊNCIO` legível sem obstrução do puck.
- **Obtido:** O círculo do puck (`r=9` em `CX=120, CY=120`) cobre o centro da palavra `SILÊNCIO` (`SI●IO`).
- **Arquivo/rota provável:** `web/js/ui/wheel.js` (linhas `332–339`).
- **Evidência:** Capturas `01_boot_locked_1366.png` e `02_active_1366_warden_open.png`.

#### `BUG-09` — Modal T6 (Biblioteca) não detalha `warnings` / `orphan_files` e exige scroll para ações
- **Passos para reproduzir:** Abrir `BIBLIOTECA` quando há warnings (`MISSING_CREDIT`, como no kit POC) ou arquivos órfãos, ou uma biblioteca com > 15 assets em `1366×768`.
- **Esperado:** Usuário consegue consultar quais arquivos são órfãos ou têm aviso de crédito incompleto, além de acessar `REVALIDAR`/`COPIAR CRÉDITOS (MD)` com praticidade.
- **Obtido:** Os contadores `AVISOS: 7` e `ÓRFÃOS: 0` são mostrados no topo, porém a tabela não destaca warnings nem lista os caminhos em `orphan_files`; os botões de ação ficam no fim da tabela abaixo da dobra em `1366×768`.
- **Arquivo/rota provável:** `web/js/ui/modals.js` (linhas `94–139`) e `web/css/components.css` (`.modal-box`).
- **Evidência:** Captura `13_modal_library_1366.png`.

#### `BUG-10` — Divergências pontuais de microcopy e feedback em relação ao catálogo `docs/design/estados.md`
- **Itens observados:**
  1. **Estado #7 (Panic Mute):** Banner exibe `(TODO ÁUDIO EM 0 dB)` (`web/js/ui/topbar.js:177`). Em áudio, `0 dB` significa ganho unitário (100% do sinal), enquanto silêncio absoluto é `−∞ dB` ou `GANHO 0`.
  2. **Estado #2 (Carregando):** Falta spinner geométrico e tooltip com nome do arquivo sendo decodificado (`web/js/ui/topbar.js:204–206`).
  3. **Estado #5 (Crossfade no Ambiente):** `ambience-mixer.js:161` não emite progresso contínuo e `ambience.js` não anima barra de crossfade no módulo Ambiente (apenas na Roda de Mood funciona).
  4. **Estado #6 (Pausado):** Botão `#btnPause` muda texto para `RETOMAR`, mas mantém ícone SVG de pausa (`❚❚`) em vez de `▶` (`web/index.html:39`).
- **Arquivo/rota provável:** `web/js/ui/topbar.js`, `web/js/audio-engine/ambience-mixer.js`, `web/index.html`.

#### `BUG-11` — Diálogos nativos `window.prompt()` e `window.confirm()` na UI
- **Passos para reproduzir:** Renomear preset, excluir preset, excluir tripulante ou excluir criatura.
- **Esperado / Melhoria desejável:** Usar modal/input inline do próprio design system (`#confirmPresetModal` já existe como padrão) para evitar bloqueio de thread JS/áudio e manter identidade visual escura em vez de popups brancos nativos do sistema operacional.
- **Arquivo/rota provável:** `web/js/ui/presets.js` (linhas `201, 249`), `web/js/ui/warden.js` (linhas `368, 494`).

---

## 4. Checklist de Prontidão para a Sessão Piloto

Antes de levar o **Warden Desk** para uma sessão real de *Mothership* (≥ 3 h), validar os seguintes pontos:

- [ ] **Corrigir `BUG-01` (P0):** Aplicar cancelamento seguro de automação (`cancelAndHoldAtTime` / helper de `dsp-utils.js`) ao atualizar volume de camada ativa em `ambience-mixer.js:231`.
- [ ] **Corrigir `BUG-02` (P1):** Permitir atualização da lista de condições da tripulação em `warden.js` mesmo quando o foco estiver no input `[data-add-cond]` (ex.: atualizar apenas as tags ou limpar/re-focar preservando estado).
- [ ] **Corrigir `BUG-03` (P1):** Elevar `min-height`/`min-width` dos controles de sessão frequentes (`.fav-star` área clicável ≥ `32×32`, `.layer-toggle`, `.layer-remove`, `#btnPresetActions`, `.btn--sm`, `.chip`) para cumprir `NF7` (`≥ 32 px`).
- [ ] **Corrigir `BUG-04` (P1):** Garantir *clamp* de `health` e `wounds` em `PATCH /api/crew/{id}` mesmo quando apenas `health_max` ou `wounds_max` forem reduzidos.
- [ ] **Corrigir `BUG-05` (P1):** Reposicionar `.toast-stack` (ex.: canto superior direito abaixo da Topbar/Presets ou canto inferior direito sobre área vazia, ou `pointer-events: none` sem cobrir `#btnStinger`) para nunca bloquear o botão de Stinger.
- [ ] **Completar conteúdo de áudio real (`PRD §6`):** O kit atual em `C:\Audio\warden-poc-kit\processed` possui apenas `7` assets (música apenas na zona `paranoia`, `environments: []`, sem `stinger`, e todos os créditos como `TODO`). Preencher as 9 zonas + combate (`≥ 20` faixas), `≥ 3` ambientes com variantes, `≥ 9` elementos, `≥ 3` camadas, `≥ 15` SFX + `≥ 2` stingers e créditos TASL reais.
- [ ] **Normalização de Loudness (`NF9`):** Garantir que todos os novos assets passem por `scripts/prepare_audio.py` (`-16 LUFS` música/ambiente, `-14 LUFS` SFX, True Peak `-2.0 dBTP`).
- [ ] **Executar Soak Test (`NF5` / `H6`):** Rodar sessão contínua no Chrome/Edge com o kit completo por 1 h–4 h monitorando `JS Heap` e ausência de vazamentos, cliques ou silêncio inesperado.
- [ ] **Validação física pré-mesa:** Testar na saída de áudio real (caixas ligadas ao notebook em `1366×768`), validar níveis de Panic Mute (`≤ 100 ms`), criar os presets da aventura piloto e fazer backup de `data/warden_desk.db` antes da sessão.
