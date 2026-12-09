# E4 — Especificação da Roda de Mood

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk — Sound Manager & Mothership Cockpit |
| **Entregável** | E4 (Etapa 2 — Especificação de Interação) |
| **Referências** | [PRD v2 §4.1](../PRD-v2-warden-desk.md) · [Briefing Designer §4](../handoff/01-briefing-designer.md) |
| **Linguagem Visual** | Mothership Companion Dark (anel P&B de 2 px, geometria técnica, cor reservada à zona ativa e combate) |

---

## 1. Geometria e Coordenadas

A Roda de Mood é um controle circular SVG interativo com **9 zonas**: **8 setores periféricos de 45°** + **1 círculo central (*Silêncio*)**.

- **Diâmetro responsivo:**
  - Em `1366×768`: `188 px` (viewBox `0 0 240 240`, centro `cx=120, cy=120`, raio externo `R = 108`).
  - Em `1920×1080`: `260 px` (mesmo viewBox escalável sem perda).
- **Círculo central (*Silêncio*):** raio `r_center = 0.28 × R` (`30.2 px` no viewBox `240×240`).
- **Orientação dos 8 setores:** o setor 0 (*Rotina*) é centralizado no **topo (0° / 12h)**, ocupando `−22.5°` a `+22.5°`, seguindo em **sentido horário** a cada `45°`:

| Índice | Slug (`mood_zone_id` / `data-mood`) | Rótulo UI (PT-BR) | Ângulo central | Faixa angular (horária a partir do topo) |
|---|---|---|---|---|
| 0 | `routine` | **ROTINA** | 0° | 337.5° – 22.5° |
| 1 | `mystery` | **MISTÉRIO** | 45° | 22.5° – 67.5° |
| 2 | `hunt` | **CAÇADA** | 90° | 67.5° – 112.5° |
| 3 | `panic` | **PÂNICO** | 135° | 112.5° – 157.5° |
| 4 | `horror` | **HORROR** | 180° | 157.5° – 202.5° |
| 5 | `tragedy` | **TRAGÉDIA** | 225° | 202.5° – 247.5° |
| 6 | `isolation` | **ISOLAMENTO** | 270° | 247.5° – 292.5° |
| 7 | `paranoia` | **PARANOIA** | 315° | 292.5° – 337.5° |
| — | `silence` | **SILÊNCIO** | Centro | `distância <= 0.28 × R` |

### Algoritmo de Hit-Test `(dx, dy) → Zona`

Dado o vetor `(dx, dy)` do centro da roda até o ponteiro (com `y` crescendo para baixo na tela):

1. `dist = Math.hypot(dx, dy)`
2. Se `dist <= 0.28 * R` → retorna `silencio`.
3. Ângulo horário a partir do topo (`12h = 0°`):
   `deg = (Math.atan2(dx, -dy) * 180 / Math.PI + 360) % 360`
4. Índice do setor:
   `index = Math.floor(((deg + 22.5) % 360) / 45)` → mapeia para os 8 slugs acima.
5. **Clamping do puck:** durante o arrasto, a posição visual do puck é limitada a `dist <= R - 10`.

---

## 2. Interação, Debounce e Estados de Zona

Para evitar crossfades acidentais enquanto o Warden arrasta o cursor através de zonas intermediárias (PRD A1):

| Ação do Warden | Comportamento | Feedback Visual |
|---|---|---|
| **Clique simples** (pointerdown + pointerup sem sair da zona) | Confirma a zona **imediatamente** ao soltar (`pointerup`). | Puck salta para o ponto clicado; setor assume estado **Tocando**; inicia crossfade. |
| **Arrasto contínuo** (`pointerdown` + `pointermove`) | Move o puck em tempo real, mas **NÃO** troca a música instantaneamente. A zona sob o cursor entra em estado **Pendente**. | Setor sob o cursor ganha preenchimento sutil + borda tracejada (`stroke-dasharray: 4 3`); anel de contagem de `600 ms` preenche ao redor do puck; o cabeçalho da roda mostra `ATUAL → PENDENTE`. |
| **Parado ≥ 600 ms** durante o arrasto | Confirma a zona pendente automaticamente sem precisar soltar. | Anel de 600 ms completa; dispara troca de zona e crossfade. |
| **Soltar (`pointerup`)** após arrasto | Confirma imediatamente a zona onde o ponteiro foi solto (cancela timer pendente). | Setor assume estado **Tocando**; inicia crossfade. |
| **Sair com `Escape` ou soltar na mesma zona já ativa** | Cancela preview sem disparar novo crossfade. | Puck retorna suavemente à posição da zona ativa. |

### Distinção visual: Zona Tocando vs. Zona Pendente
- **Zona Tocando (Confirmada):** preenchimento translúcido na cor da zona (`18%`), borda sólida de `2 px` na cor da zona, rótulo em branco puro (`#ffffff`) bold, puck preenchido sólido com contorno preto de `2 px`.
- **Zona Pendente (Hover/Arrasto):** preenchimento leve (`10%`), borda tracejada de `1.5 px` na cor da zona destino, rótulo sublinhado/destacado, e o readout acima exibe `MISTÉRIO ▸ HORROR` enquanto aguarda confirmação.

---

## 3. Feedback de Transição (Crossfade 2–4 s)

Quando uma troca de zona (ou entrada/saída de combate) dispara crossfade:
- Uma **barra de progresso linear de `3 px`** na base do readout da roda (ou anel fino na borda externa do círculo) anima de `0%` a `100%` acompanhando `crossfadeProgress` do motor de áudio (2–4 s).
- O meta-rótulo no canto do módulo muda discretamente de `XFADE 3.0s` para `TRANSITANDO 62%` em `JetBrains Mono` (`tabular-nums`).
- Ao concluir (`100%`), a barra desaparece suavemente (`opacity 0` em `250 ms`) sem deslocar nenhum elemento (zero layout shift).

---

## 4. Modo Combate (Trava e Retorno)

- **Ativação:** 1 clique no botão pílula dedicado **`MODO COMBATE`** logo abaixo da roda (altura `36 px`, largura total do módulo).
- **Estado visual em Combate:**
  1. O tema dinâmico (`--accent-mood`) transita rapidamente (`300 ms`) para **Vermelho Crítico (`#ff3344`)**.
  2. A Roda de Mood recebe uma **camada de bloqueio semitransparente** (`rgba(10, 0, 2, 0.72)`) com borda externa vermelha de `2 px`, ícone de cadeado + texto central **`COMBATE ATIVO`** + subtexto `RETORNA A: <ZONA ANTERIOR>`.
  3. Interações de clique/arrasto na roda ficam desabilitadas (`pointer-events: none`) para evitar toques acidentais na adrenalina do combate.
  4. O botão abaixo da roda muda para preenchimento vermelho sólido com texto branco: **`SAIR DO COMBATE (VOLTAR A MISTÉRIO)`**.
- **Retorno:** 1 clique no botão desativa o Modo Combate, destrava a roda e dispara crossfade de volta à zona anterior.

---

## 5. Zona Vazia (Sem Faixas na Biblioteca)

- Se uma zona tiver `track_count === 0`, o rótulo do setor na roda exibe um indicador sutil de indisponibilidade (`opacity: 0.45`).
- Se o Warden ainda assim clicar/confirmar essa zona:
  - A **música atual continua tocando** sem interrupção (PRD A2).
  - O puck retorna à zona que está tocando.
  - Um **toast não bloqueante** aparece no canto inferior esquerdo da área do Sound Manager por `4 s`: *"Zona [Nome] sem faixas cadastradas. Mantendo trilha atual."*

---

## 6. Rótulos e Hierarquia

Acima da roda, uma cápsula de telemetria (`wheel-readout`) exibe sempre duas linhas (ou linha única em `1366×768`):
- **Primário (destaque a 60 cm):** Nome da zona ativa em `Space Grotesk` `18px–20px`, `700`, `UPPERCASE`, na cor `--accent-mood` (ou branco sobre pill).
- **Secundário:** Nome da faixa atual em `JetBrains Mono` `11px`, `#9aa4b2`, com `text-overflow: ellipsis` (ex.: `cold_telemetry_02.ogg`). Em Silêncio, exibe `Sem música / Drone mínimo`.

---

## 7. Paleta de Cores por Zona (WCAG AA sobre Fundo Escuro)

Todas as 9 cores + Vermelho de Combate foram calibradas para **contraste ≥ 4.5:1** sobre `#000000` e `#0a0c0f`, mantendo a sobriedade sci-fi da base P&B do Mothership Companion:

| Zona | Token CSS | Hex Principal | Surface Dim (`rgba`) | Contraste sobre `#0a0c0f` | Caráter Emocional |
|---|---|---|---|---|---|
| **Rotina** | `--mood-routine` | `#34d399` | `rgba(52, 211, 153, 0.16)` | 10.6 : 1 (AAA) | Verde-menta operacional, turnos normais |
| **Mistério** | `--mood-mystery` | `#22d3ee` | `rgba(34, 211, 238, 0.16)` | 11.2 : 1 (AAA) | Ciano frio, sensores e anomalias |
| **Caçada** | `--mood-hunt` | `#f59e0b` | `rgba(245, 158, 11, 0.18)` | 9.3 : 1 (AAA) | Âmbar tenso, perseguição |
| **Pânico** | `--mood-panic` | `#fb7185` | `rgba(251, 113, 133, 0.18)` | 7.6 : 1 (AAA) | Coral-alerta, adrenalina e colapso |
| **Horror** | `--mood-horror` | `#c084fc` | `rgba(192, 132, 252, 0.18)` | 7.8 : 1 (AAA) | Violeta cósmico, pavor alienígena |
| **Tragédia** | `--mood-tragedy` | `#60a5fa` | `rgba(96, 165, 250, 0.18)` | 7.7 : 1 (AAA) | Azul melancólico, perda de tripulante |
| **Isolamento** | `--mood-isolation` | `#94a3b8` | `rgba(148, 163, 184, 0.16)` | 7.5 : 1 (AAA) | Prata-vácuo, silêncio orbital |
| **Paranoia** | `--mood-paranoia` | `#facc15` | `rgba(250, 204, 21, 0.18)` | 13.0 : 1 (AAA) | Amarelo ácido, desconfiança |
| **Silêncio** | `--mood-silence` | `#e2e8f0` | `rgba(226, 232, 240, 0.12)` | 15.8 : 1 (AAA) | Branco neutro, pausa dramática |
| **Combate** | `--mood-combat` | `#ff3344` | `rgba(255, 51, 68, 0.22)` | 5.4 : 1 (AA+) | Vermelho crítico, modo de alerta total |

> **Regra de acessibilidade:** A cor da zona nunca é o único indicador — o nome da zona, a posição do puck, a borda do setor ativo e o rótulo de texto garantem leitura perfeita mesmo para daltonismo.
