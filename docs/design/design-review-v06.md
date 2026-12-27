# Design Review — Warden Desk `v0.6` (`main` `bd9b450`)

| Campo | Valor |
|---|---|
| **Autor** | Designer Sênior (`role:designer`) |
| **Solicitante** | PM (`role:pm`) |
| **Escopo** | Revisão visual e ergonômica única pós-evoluções `v0.6` (`#5`, `#10`, `#14`–`#17`, `#19`, `#21`) |
| **Fontes auditadas** | `docs/manual/screenshots/` (`02`, `03`, `05`, `06`, `07`, `09`, `10`), `web/index.html`, `web/css/{tokens,layout,components}.css` |
| **Critério** | Princípio KISS (`docs/METODOLOGIA.md`): somente ajustes de alto retorno na mesa de RPG |

---

## Veredito Geral

A identidade **Mothership Companion Dark** está muito bem executada: contraste excelente para mesa com pouca luz, Roda de Mood e tema dinâmico muito claros, cards de SFX com progresso + loop `∞` legíveis a 60 cm, e o badge `SILENCIADO PELO MOOD` comunica o estado sem ambiguidade.

Abaixo estão **8 pontos cirúrgicos** (4 `P1` e 4 `P2`) que fecham os atritos restantes sem aumentar complexidade.

---

## Prioridade P1 — Alto Impacto na Mesa

### P1.1 — Painel do Warden focado em `WARDEN`: layout Master-Detail em 2 colunas (`09`)
- **Problema:** em `body.sound-collapsed` (`09-warden-expandido-notas.png`), todo o painel continua empilhado em coluna única de `~1320 px`: a lista de notas fica presa em `max-height: 112px` (apenas 3 linhas) e o `<textarea>` estica linhas de ~180 caracteres (cansaço visual na leitura/escrita).
- **Correção KISS (CSS puro em `layout.css` / `components.css`, sem JS novo):**
  - Quando `body.sound-collapsed`:
    1. Agrupar `OBJETIVO DA CENA` e `AMEAÇA / CLOCK` lado a lado (`grid-template-columns: 1fr 1fr`).
    2. Transformar `.notes-workspace` em **2 colunas** (`grid-template-columns: 320px 1fr`): coluna esquerda com busca, chips de categoria e `.notes-list` em altura total (`max-height: none`); coluna direita com título, categoria/vínculo e `<textarea>` com medida confortável (`max-width: 78ch`).

### P1.2 — Toast cobrindo o cabeçalho do Painel Warden e as abas (`03`, `09`, `10`)
- **Problema:** `.toast-stack` está fixado em `top: 92px; right: 16px` (`web/css/components.css:1617`). Sempre que um toast dispara (ex.: *"Motor de áudio destravado e pronto."*), ele **tampa `APOIO DO WARDEN`, o indicador `● SALVO` e as abas `TRIPULAÇÃO` / `BESTIÁRIO`**.
- **Correção KISS:** mover `.toast-stack` para **`bottom: 14px; right: 16px`** (ou `bottom: 58px; left: 16px`, acima do Stinger, conforme `docs/design/estados.md`). Nunca sobrepõe abas, `● SALVO` nem `PANIC MUTE`.

### P1.3 — Barra de Presets em `1366×768`: remover `⋮` duplicado e separar foco de visão (`02`, `03`)
- **Problema:** cada aba de preset já possui seu próprio botão `⋮`, mas `.presets-right` também exibe um `⋮` solto (`#btnPresetActions`), somando 5 controles à direita (`ATUALIZAR PRESET` + `⋮` + `+ PREPARAR` + `+ PRESET` + `[ SOM | AMBOS | WARDEN ]`) e comprimindo o espaço das abas em `1366×768`.
- **Correção KISS:**
  - Remover o `#btnPresetActions` redundante da direita (manter `⋮` apenas na aba ativa).
  - Inserir um divisor vertical discreto (`1px solid var(--border)`, `height: 18px`) entre as ações de preset (`ATUALIZAR` / `+ PREPARAR` / `+ PRESET`) e o segmented `[ SOM | AMBOS | WARDEN ]`, separando visualmente *gestão de cena* de *layout da tela*.

### P1.4 — Editor de Presets em Silêncio: quebra de texto em `SEM ENERGIA` (`06`)
- **Problema:** em `06-editor-presets-silencio.png`, dentro do drawer (`440 px`), o segmented `VARIANTE` divide linha com o `<select>` de `AMBIENTE`, fazendo `SEM ENERGIA` quebrar em duas linhas (`SEM` / `ENERGIA`) coladas na borda.
- **Correção KISS:** no drawer do editor, colocar `AMBIENTE` em uma linha inteira e o segmented `VARIANTE` na linha seguinte com `width: 100%` e `white-space: nowrap` nos `.seg-btn`.

---

## Prioridade P2 — Polimento Visual & Consistência

### P2.1 — Cards de SFX: contraste do `∞` inativo e cor dinâmica no loop ativo (`10`)
- **Observação:** o preenchimento de progresso e o destaque da borda em `10-sfx-loop-e-progresso.png` estão excelentes e legíveis a 60 cm.
- **Ajustes KISS:**
  - `.sfx-loop-toggle` inativo: usar `color: var(--text-dim)` e `font-size: 14px` para o `∞` ficar mais nítido antes do hover.
  - `.sfx-loop-toggle.is-active` (`components.css:1057`): trocar `var(--accent-cyan)` / `var(--accent-cyan-dim)` por **`var(--accent-mood)` / `var(--accent-mood-dim)`**, mantendo coerência com o tema dinâmico em *Rotina*, *Caçada* ou *Combate*.

### P2.2 — Catálogo de Ambientes exibindo slugs em inglês (`05`)
- **Problema:** em `05-catalogo-ambientes.png`, o subtítulo dos cards exibe `VARIANTES: NORMAL / EMERGENCY / NO_POWER`, vazando slugs técnicos da API para a UI em PT-BR.
- **Correção KISS:** mapear `normal → Normal`, `emergency → Emergência`, `no_power → Sem Energia` na renderização da lista do Catálogo.

### P2.3 — Seletor `BASE` no bloco Ambiente truncando nome (`02`, `03`)
- **Problema:** `BASE Cargueiro Indus...` trunca o rótulo ao lado do texto `LOOP` à direita.
- **Correção KISS:** ampliar levemente o `min-width` do `<select>` de Som Base (ex.: `200 px`) e remover o texto redundante `LOOP` quando não houver crossfade ativo (mantendo o espaço livre para o badge `SILENCIADO PELO MOOD` quando ativo).

### P2.4 — Alinhamento com a Issue #7 (`BUG-09`..`BUG-11`) — Pacote Único de Polimento
Para evitar múltiplas rodadas pequenas no Tech Lead, recomenda-se unificar em **1 pacote de polimento (`Polish Pass`)**:
- **Bloco A (Layout & UX imediata — recomendado agora):** `P1.1` (Warden 2 colunas) + `P1.2` (Toast) + `P1.3` (Barra Presets) + `P1.4` (Drawer Variante) + `P2.1`–`P2.3`.
- **Bloco B (Issue #7 — pode ir no mesmo PR ou logo na sequência):**
  - `BUG-11` (`window.prompt`/`window.confirm` → modal padrão Mothership): alto ganho de coesão visual na mesa; o modal `#confirmPresetModal` já existe e pode ser reutilizado como modal genérico de confirmação/input (KISS).
  - `BUG-10` (microcopy de estados): revisar junto após a remoção do botão `PAUSA` (`#16`), atualizando `docs/design/estados.md` para remover o Estado #6 (`Pausado`).
  - `BUG-09` (warnings/órfãos no Modal T6): manter no mesmo pacote se o Tech Lead já mexer em `modals.js`; caso contrário, pode permanecer para pós-piloto sem impacto em sessão ao vivo.
