# E5 — Design System v0 (Warden Desk)

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk — Sound Manager & Mothership Cockpit |
| **Entregável** | E5 (Etapa 2 — Design System + Tokens) |
| **Arquivo de tokens** | [tokens.css](tokens.css) |
| **Identidade visual** | **Mothership Companion Dark** (referência [referencias.mp4](../referencias.mp4)) + base de cockpit escuro do [mockup](../warden-sound-cockpit.html) |

---

## 1. Princípios da Identidade Visual

1. **Silêncio Visual em P&B Espacial:** a estrutura do cockpit usa preto profundo (`#000000` / `#0a0c0f`), superfícies grafite (`#12151a`) e **bordas brancas nítidas de `2 px`** em containers arredondados (`12–14 px`) e botões em formato **pílula (`999 px`)**.
2. **Cor como Sinal, Nunca Decoração:** como a base é monocromática de alto contraste, toda cor na tela significa estado real:
   - `--accent-mood`: indica a **zona de mood ativa** (transição suave de `600 ms`).
   - `--accent-red` (`#ff3344`): exclusivo para **Modo Combate** e **Panic Mute**.
   - `--accent-green` (`#22c55e`): áudio ativo, camada ligada, autosave concluído.
   - `--accent-amber` (`#f59e0b`): alerta não bloqueante (preset modificado `●`, asset ausente, aviso).
3. **Leitura a 60 cm sem Depender só da Cor:** todo estado crítico combina **cor + rótulo em caixa alta + ícone geométrico** (SVGs de traço uniforme `1.8 px`, estilo Lucide — nunca emojis).
4. **Alvos de Sessão ≥ 32 px:** todo botão, aba, toggle, stepper `+`/`−` e pad usado durante a mesa respeita `--hit-min: 32px`.

---

## 2. Tipografia

| Papel | Família (`tokens.css`) | Pesos | Uso |
|---|---|---|---|
| **Display / Controles** | `Jost` (`--display`, irmã geométrica da Futura usada no Mothership) | `600`, `700`, `800` | Títulos de módulo, botões pílula, nome da zona de mood, nome do ambiente, números de status (`18 / 18`) |
| **Telemetria / Dados** | `JetBrains Mono` (`--mono`) | `500`, `700` | Nome da faixa, porcentagens de volume (`tabular-nums`), abas de preset, tags de condição, filtros e hints de atalho (piso ≥ 11px) |
| **Leitura / Notas** | `IBM Plex Sans` (`--sans`) | `400`, `500`, `600` | Objetivo da cena, ameaça/clock, notas da sessão, táticas do bestiário |

---

## 3. Catálogo de Componentes Mínimos (Briefing §5)

| Componente | Variantes & Estados | Regras Visuais (Mothership Companion Dark) |
|---|---|---|
| **Botão (`.btn`)** | `primary` (branco sólido / texto preto), `secondary` (preto / borda `1.5–2px` branca), `ghost`, `danger` / **Panic Mute** (`2px solid --accent-red`) | `border-radius: var(--radius-pill)`, `min-height: 32px`, `Space Grotesk` uppercase bold. Panic Mute tem posição fixa no canto superior direito e preenchimento vermelho sólido quando ativo. |
| **Toggle On/Off** | `off` (contorno cinza, texto dim), `on` (borda `--accent-green` ou `--accent-mood`, preenchimento dim) | Usado em Elementos contextuais e Camadas livres. Transição `140ms`. |
| **Slider de Volume** | Padrão horizontal (`Master`, `Intensidade`, `Canais`, `Camadas`) | Trilha fina de `4px`, preenchimento na cor de acento (`--accent-white` ou `--accent-mood`), thumb circular branco com contorno preto, valor percentual em `tabular-nums`. |
| **Chip de Categoria** | `normal`, `active` (preenchido branco / texto preto ou borda `--accent-white`) | Formato pílula, altura `28–32px`, usado em filtros de SFX e Catálogo de Ambientes. |
| **Aba de Preset** | `normal`, `active` (borda `2px --accent-mood` + texto branco), `modified` (ponto âmbar `●` antes do título + tooltip "Alterado") | Sempre visível na barra de Presets no topo. Menu `⋮` contextual na aba ativa. |
| **Card / Pad de SFX** | `normal`, `hover` (borda `--accent-mood`), `triggered` (flash de `220ms` com preenchimento `--accent-mood-dim` e borda branca), `favorite` (ícone estrela `★` preenchido) | `border-radius: var(--radius-md)`, altura mínima `46px`. Reserva canto superior direito para badge tracejado de atalho da Fase 2. |
| **Botão de Elemento** | `off`, `on` (borda `--accent-mood`, fundo `--accent-mood-dim`), `hover` | Grade fixa de até 5 botões por ambiente, altura `38px`, ícone SVG + rótulo curto. |
| **Slot de Camada** | `empty` (borda tracejada `+ ADICIONAR CAMADA`), `filled-off`, `filled-on` (toggle ON + nome + slider + botão remover `×`) | Grade 2×2 (4 slots fixos), altura `38px`. |
| **Cápsula de Stat & Stepper `+`/`−`** | `Health (18 / 18)`, `Wounds (0 / 2)`, `Stress (3 / 2)` | Inspirado no *Status Report* do `referencias.mp4`: cápsula pílula com borda `1.5px` branca e barra `/` central, ladeada por botões `−` e `+` de `32×32px` (sem modal!). |
| **Tag de Condição** | Pílula sólida escura com borda branca ou vermelha (`TRAUMA`, `FRIGHTENED`) + `×` para remover | Adição inline por campo `+ condição` no rodapé do card do tripulante. |
| **Painel Recolhível** | `expanded` (`340px` em 1366 / `420px` em 1920), `collapsed` (trilho vertical de `38px` com rótulo rotacionado) | Transição de largura sem perder o estado da aba selecionada. |
| **Toast / Aviso** | `info`, `warning` (zona vazia, asset ausente), `error`, `success` (preset salvo) | Fixo no canto inferior esquerdo do Sound Manager (`z-index: 70`), não bloqueante, auto-dismiss em `4s` (exceto erros críticos). |

---

## 4. Sincronia #2 com o Arquiteto — Estrutura Front-End e Convenção de CSS

Para que o protótipo E7 vire base direta da **M1** sem reescrita e **sem etapa de build** (alinhado ao Briefing do Arquiteto §1 e ADR-007):

```text
web/
├── index.html               # Evolução direta de docs/design/prototype/cockpit.html
├── styles/
│   ├── tokens.css           # Cópia direta de docs/design/tokens.css
│   ├── base.css             # Reset, tipografia, scrollbars, focus rings
│   ├── layout.css           # Topbar, barra de presets, grid Sound Manager + Warden
│   └── components.css       # Botões, pílulas, roda SVG, pads SFX, cápsulas de crew, drawers/modais
└── js/
    ├── main.js              # Bootstrap ES Module
    ├── state-store.js       # Estado reativo + sincronia com API
    ├── audio-engine.js      # Grafo Web Audio (M1)
    ├── api-client.js        # Chamadas FastAPI
    └── ui/                  # Renderizadores por módulo (wheel.js, ambience.js, sfx.js, warden.js)
```

### Convenção de CSS
- **Custom Properties (`tokens.css`) como única fonte de verdade:** nenhum hex solto nos componentes.
- **Classes semânticas curtas** (`.btn`, `.btn--primary`, `.btn--panic`, `.preset-tab`, `.sfx-pad`, `.stat-capsule`), sem frameworks pesados nem pré-processadores.
- **Estados via atributos `data-*` ou classes `is-*`:** `<body data-mood="horror" data-combat="true" data-panic="false" data-audio="locked">` permite que todo o tema dinâmico e os estados globais respondam em CSS puro com `transition: border-color var(--dur-mood) var(--ease-out)`.
