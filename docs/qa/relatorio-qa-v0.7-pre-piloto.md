# Relatório de QA Pré-Piloto — Warden Desk `v0.7`

- **Branch / Commit testado:** `main` (`9ac57ae`)
- **Executor:** Engenheiro de QA Sênior
- **Ambiente de Teste:**
  - Servidor QA isolado na porta `8428` (`http://127.0.0.1:8428`), banco SQLite e log em `%TEMP%\warden-qa-v07`, `WARDEN_AUDIO_DIR=c:\Marcel\rpg-os\audio-library\processed` (`184` ativos)
  - Navegador real: Google Chrome headless (`Playwright channel="chrome"`, flag `--enable-precise-memory-info` no soak)
  - Resoluções auditadas: `1366×768` e `1920×1080`
- **Veredito Final:** **`APROVADO PARA SESSÃO PILOTO`**

> [!NOTE]
> Zero bugs bloqueadores (**P0**) ou de alta severidade (**P1**) foram encontrados nos 3 blocos de validação. Foi observada apenas uma nota informativa (**P2** não bloqueadora) durante rajada extrema no soak test.

---

## 1. Bloco 1 — Sanidade, Estática & Integridade da Biblioteca

| Verificação | Comando / Endpoint | Resultado Obtido | Status |
| :--- | :--- | :--- | :--- |
| Suíte automatizada Python | `.venv\Scripts\pytest.exe -v` | `36 passed, 1 warning` em `8.56s` | **PASS** |
| Linter Python | `.venv\Scripts\ruff.exe check .` | `All checks passed!` | **PASS** |
| Formatação Python | `.venv\Scripts\ruff.exe format --check .` | `37 files already formatted` | **PASS** |
| Hex literais fora de `tokens.css` | `rg -n "#[0-9a-fA-F]{3,8}\b" web/ -g "!web/css/tokens.css"` | `0` ocorrências (`exit code 1`) | **PASS** |
| Diálogos nativos (`prompt`/`confirm`/`alert`) | `rg -n --pcre2 "window\.(prompt\|confirm\|alert)\|..." web/js/` | `0` chamadas em código (apenas JSDoc em `web/js/ui/dialog.js:92`) + `0` eventos `dialog` no E2E/Soak | **PASS** |
| Proteção `.gitignore` | `git check-ignore -v audio-library/ data/warden_desk.db* data/warden_desk.log .env` | Todos ignorados pelo `.gitignore` | **PASS** |
| Saúde do Servidor QA | `GET /api/health` | `status: ok`, `audio_dir_exists: true`, `audio_dir_ok: true`, `db_ok: true` | **PASS** |
| Validação do Catálogo (`library.yaml`) | `GET /api/library/validation` | `184 / 184` assets disponíveis, `0` erros, `0` avisos, `0` arquivos órfãos | **PASS** |

---

## 2. Bloco 2 — Regressão E2E no Chrome (`1366×768` e `1920×1080`)

### 2.1 Matriz Funcional (`v0.7`)

| Issue / Escopo | Cenário Validado | Evidência Observada | Status |
| :--- | :--- | :--- | :--- |
| **Boot & Autoplay** | Destrave via `#btnSessionState` | `body[data-audio]` transitou de `locked` para desbloqueado sem erros | **PASS** |
| **#14 Modo `SILÊNCIO`** | Entrar em `silence` a partir de zona musical com Camada Slot 1 ligada e sair para `mystery` | `#ambSilencedBadge` exibido em `silence` e ocultado ao retornar para `mystery`; Camada Slot 1 permaneceu `.layer-toggle.is-on`; SFX disparou normalmente (`ÚLTIMO: PORTA METÁLICA PESADA`) | **PASS** |
| **#15 BASE ao vivo & Custom Env CRUD** | Troca de `#ambBaseSelect` (`32` opções) + Criar, Editar e Excluir ambiente personalizado (`QA Reator Teste` → `QA Reator Editado`) | Troca de Som Base aplicada ao vivo; ambiente personalizado criado com badge `CUSTOM`, editado e excluído via `#appDialogModal` | **PASS** |
| **#16 Sem Pausa + Panic Mute** | Ausência de `#btnPause`/botão "PAUSA" + latência in-page do `#btnPanic` | `#btnPause` ausente; latência in-page `click -> body[data-panic="true"]` medida em **`3.3 ms`** (`<= 100 ms`) | **PASS** |
| **#17 SFX Progresso + Loop (`∞`)** | Disparo normal e ciclo completo de loop no card `sfx_01_selagem_airlock` | `.sfx-pad.is-playing` exibiu preenchimento visual; `.sfx-loop-toggle` + 1º clique ativou `.is-looping` (sustentado); 2º clique encerrou `.is-looping` | **PASS** |
| **#19 Foco `[SOM \| AMBOS \| WARDEN]`** | Alternância pelos botões `#btnViewBoth`, `#btnViewSound`, `#btnViewWarden` e retorno via `#btnExpandSound` | Layout reorganizado nas 2 resoluções; `#soundCollapsedRail` visível e funcional no modo `WARDEN` | **PASS** |
| **#20 Notas Master-Detail** | Criar nota (`+ NOVA`), editar título/categoria/vínculo preset/corpo, autosave, busca, filtro por categoria, F5 e exclusão | Autosave atingiu `SALVO` em **`932.59 ms`** (`<= 2 s`); filtro/busca localizaram a nota; conteúdo persistiu após F5; exclusão via `#appDialogModal` concluiu sem diálogo nativo | **PASS** |
| **#21 Toasts sem cobrir Stinger** | Bounding box de `#toastStack` vs `#btnStinger` em `1366×768` | `#btnStinger`: `x=[24..770.2], y=[712..748]`; `#toastStack`: `x=[1058..1350], y=[673.2..754]` — **`overlap: false`** | **PASS** |
| **#7 Modal T6 (Validação)** | Abertura de `#libraryModal` e conferência de contadores/containers | Resumo `ASSETS: 184 / 184 ERROS: 0 AVISOS: 0 ÓRFÃOS: 0`, `#libraryIssuesContainer` presente e `184` linhas na tabela | **PASS** |
| **#6 Atalhos + Negativos** | `Space` (Panic), `C` (Combate), `S` (Stinger), `1` (Favorito) + digitação em `#notesSearch`, `#sceneNotes` e `#libraryModal` | Atalhos funcionaram globalmente e foram **bloqueados** ao digitar em busca/notas e com modal aberto | **PASS** |
| **Console / Rede / Diálogos** | Listeners `console.error`, `pageerror`, `status >= 400`, `dialog` | `0` console errors, `0` pageerrors, `0` erros HTTP, `0` diálogos nativos | **PASS** |

### 2.2 Ergonomia, Layout & Alvos (`1366×768` e `1920×1080`)

| Cenário (`viewport_modo`) | `docScrollY` | `docScrollX` | `smScrollY` | `smScrollX` | Alvos visíveis `< 32 px` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `1366x768_both` | `0` | `0` | `0` | `0` | `0` |
| `1366x768_sound` | `0` | `0` | `0` | `0` | `0` |
| `1366x768_warden` | `0` | `0` | `0` | `0` | `0` |
| `1920x1080_both` | `0` | `0` | `0` | `0` | `0` |
| `1920x1080_sound` | `0` | `0` | `0` | `0` | `0` |
| `1920x1080_warden` | `0` | `0` | `0` | `0` | `0` |

Inspeção visual dos screenshots em `1366×768` (`AMBOS`, `SOM`, `WARDEN`, Modal T6) e `1920×1080` (`AMBOS`) confirmou contraste adequado em tema escuro, ausência de texto cortado ou sobreposto e posicionamento limpo da pilha de toasts à direita do botão `STINGER`.

---

## 3. Bloco 3 — Soak Test Acelerado (`NF5` — 10 minutos contínuos)

- **Duração real executada:** `601.2 s` (`10m 07s` com setup/teardown) em Chrome `1366×768`
- **Volume de carga simulada:** **`411` ciclos** contendo:
  - `411` trocas de zona na Roda de Mood (incluindo `silence`)
  - `274` alternâncias de Modo Combate (`C`)
  - `411` trocas de ambiente/variante e `399` trocas de Som Base ao vivo
  - `1233` disparos de SFX, `206` ciclos completos de SFX em loop (`∞`) e `411` Stingers (`S`)
  - `206` trocas de Preset de Cena, `137` edições de nota com autosave e `164` alternâncias de Panic Mute (`Space`)

### 3.1 Série Temporal de Recursos (Amostras a cada 60 s)

| Tempo (`s`) | Ciclos | JS Heap Usado (`MB`) | JS Heap Total (`MB`) | Nós DOM | `smScroll (Y/X)` | Tempo Médio Ciclo (`ms`) | Erros (`console/page/http`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0.0` | `0` | `4.44` | `7.57` | `1364` | `0 / 0` | `0.0` | `0 / 0 / 0` |
| `60.3` | `42` | `4.97` | `13.08` | `1438` | `0 / 0` | `1227.0` | `0 / 0 / 0` |
| `120.3` | `81` | `6.80` | `16.33` | `1438` | `0 / 0` | `1326.5` | `0 / 0 / 0` |
| `180.2` | `118` | `8.63` | `18.58` | `1437` | `0 / 0` | `1405.2` | `0 / 0 / 0` |
| `240.3` | `156` | `8.42` | `20.83` | `1437` | `0 / 0` | `1372.3` | `0 / 0 / 0` |
| `301.2` | `195` | `8.87` | `22.58` | `1438` | `0 / 0` | `1349.4` | `0 / 0 / 0` |
| `361.4` | `235` | `10.22` | `23.33` | `1437` | `0 / 0` | `1295.1` | `0 / 0 / 0` |
| `420.2` | `273` | `9.34` | `24.33` | `1437` | `0 / 0` | `1335.2` | `0 / 0 / 0` |
| `480.5` | `314` | `11.57` | `24.84` | `1438` | `0 / 0` | `1261.9` | `0 / 0 / 0` |
| `540.7` | `365` | `11.37` | `25.83` | `1439` | `0 / 0` | `972.7` | `0 / 0 / 0` |
| `601.2` | `411` | `11.39` | `26.59` | `1438` | `0 / 0` | `1104.9` | `0 / 0 / 0` |

- **Avaliação de estabilidade:** Nós DOM estabilizados em `1437–1439` por 9 minutos inteiros (sem vazamento de elementos). Heap JS estabilizado em platô `9.34–11.57 MB` (de `4192 MB` de limite) nos minutos finais, sem degradação de latência.

### 3.2 Auditoria do Log do Servidor (`warden_desk.log`)

- **Tamanho do log após E2E + Soak:** `544.894` bytes (`4.605` linhas)
- **`ERROR` / `CRITICAL` / `Traceback` / `NotSupportedError`:** `0`
- **Observação P2 (não bloqueadora):** Foram registrados `2` avisos `[CLIENT] WARNING` em `engine:assetError` (`music_02_presenca_estranha` e `music_01_combate_industrial`: `"The play() request was interrupted by a call to pause()."`) em meio às `685` trocas combinadas de mood+combate com intervalo de `120–150 ms` no soak (taxa de `0,29%`). O deck tratou a corrida sem lançar exceção não capturada, sem `console.error` e sem interromper os ciclos seguintes.

---

## 4. Checklist Final de Prontidão para Sessão Piloto

- [x] Todos os testes automatizados (`36/36`) e checks de qualidade (`ruff check`, `ruff format`) aprovados.
- [x] Catálogo de `184/184` ativos válido sem erros, avisos ou arquivos órfãos.
- [x] Todas as funcionalidades `v0.7` (`#14`, `#15`, `#16`, `#17`, `#19`, `#20`, `#21`, `#7`, `#6`) validadas E2E no Chrome em `1366×768` e `1920×1080` com `0` scroll e `0` alvos `< 32 px`.
- [x] Soak test de 10 minutos (`411` ciclos) concluído sem vazamento de DOM/memória e sem falhas HTTP ou JS.
- [x] Ambiente temporário de QA encerrado e removido (`%TEMP%\warden-qa-v07`), preservando código de produção e a instância em execução na porta `8420`.
