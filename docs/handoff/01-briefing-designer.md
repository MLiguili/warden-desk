# Briefing PM → Designer (UX/UI) — Warden Desk

| Campo | Valor |
|---|---|
| **De / Para** | PM → Designer de Produto (UX/UI) |
| **Fonte da verdade** | [PRD v2](../PRD-v2-warden-desk.md) |
| **Referências** | Interação: [vídeo SoundTale](../Screenrecorder-2026-12-08-18-48-19-830.mp4) · Identidade visual: [mockup HTML](../warden-sound-cockpit.html) |
| **Trabalha em paralelo com** | Arquiteto ([briefing](02-briefing-arquiteto.md)) |
| **Prazo-alvo** | Fim da M0 (~1–2 semanas) |
| **Pasta de entrega** | `docs/design/` |

---

## 1. Contexto em 30 segundos

O usuário é **um Warden de Mothership** numa **mesa presencial**, com pouca luz, olhando o notebook entre uma fala e outra para os jogadores. Ele tem **segundos** para mudar o clima e não pode "procurar arquivo". A interface precisa ser operada com **atenção periférica**: dá para entender o estado de relance e cada ação importante leva 1 clique.

**Fórmula de design:** *modelo de interação do SoundTale* + *pele "terminal industrial" do mockup HTML*.

---

## 2. Problemas de design a resolver

1. **Hierarquia:** o Sound Manager é o protagonista (DP8). O painel do Warden fica ao lado, recolhível, e não disputa atenção.
2. **Roda de Mood** com 9 zonas (8 na borda + Silêncio no centro) e **Modo Combate** (DP1–DP3).
3. **Ambiente** com variantes de estado da nave, intensidade, até 5 elementos contextuais e até 4 camadas livres (DP5).
4. **SFX** com disparo rápido, categorias, busca, favoritos e Stinger sempre visível.
5. **Presets de Cena como abas** sempre visíveis, com estado "modificado" (DP6).
6. **Tema dinâmico:** o acento da interface segue a zona/combate (DP7), **sem depender só da cor** para comunicar estado.
7. **Estados do sistema:** áudio bloqueado, carregando, asset ausente, pausado, Panic ativo, combate.

---

## 3. Entregáveis

| # | Entregável | Formato | Critério de aceite |
|---|---|---|---|
| E1 | **Jornada do Warden** (pré-sessão → ao vivo → pós-sessão) | Markdown + Mermaid em `docs/design/jornada.md` | Cobre preparar presets, iniciar sessão, trocar cena, entrar/sair de combate, panic e encerrar |
| E2 | **Mapa de telas e fluxos** | `docs/design/fluxos.md` | Inclui: Iniciar Sessão, Cockpit, Catálogo de Ambientes, Seletor de Camada, Gestão de Presets, Painel Warden (3 abas), Biblioteca/Créditos, Configurações |
| E3 | **Wireframes low-fi** do Cockpit | Imagem ou HTML estático em `docs/design/wireframes/` | Nas resoluções 1366×768 **e** 1920×1080, com painel do Warden aberto **e** recolhido, **sem scroll** na área do Sound Manager em 1366×768 |
| E4 | **Especificação da Roda de Mood** | `docs/design/spec-roda-mood.md` | Ver seção 4 |
| E5 | **Design System v0** | `docs/design/design-system.md` + `tokens.css` | Ver seção 5 |
| E6 | **Catálogo de estados** | Tabela em `docs/design/estados.md` | Cada estado da seção 6 tem uma representação visual e textual definida |
| E7 | **Protótipo hi-fi estático** (evolução do mockup) | `docs/design/prototype/cockpit.html` (HTML/CSS, JS só para navegação e estados, **sem áudio**) | Vai servir de base direta para o front-end da M1; usa apenas `tokens.css` |

---

## 4. Especificação da Roda de Mood (E4) — o que precisa definir

- **Geometria:** 8 setores de 45° + círculo central (Silêncio), com raio sugerido de ~25–30%. A ordem horária a partir do topo é: *Rotina, Mistério, Caçada, Pânico, Horror, Tragédia, Isolamento, Paranoia*.
- **Interação:** clique em um ponto e arrasto. A zona só é **confirmada** ao soltar ou após **600 ms parado**. Defina como mostrar a zona "pendente" e a zona "tocando".
- **Feedback de transição:** indicar que um crossfade está em andamento (2–4 s), sem poluir a tela.
- **Modo Combate:** botão dedicado, roda travada e visualmente "em alerta", como voltar ao estado anterior.
- **Zona vazia** (sem faixas): aviso não bloqueante.
- **Rótulos:** nome da zona ativa em destaque e nome da faixa atual de forma secundária.
- **Cor por zona:** paleta de 9 cores + vermelho de combate, **todas legíveis** sobre o fundo escuro.

---

## 5. Design System v0 (E5)

- **Partir dos tokens do mockup** (`:root` do `warden-sound-cockpit.html`): `--bg-void`, `--bg-panel`, `--accent-amber`, `--accent-cyan`, `--accent-red`, fontes mono/sans.
- **Adicionar:**
  - Tokens de **acento dinâmico** (`--accent-mood`) e as paletas por zona.
  - Escala de espaçamento e de tipografia.
  - Raios e duração/curvas de animação (o tema dinâmico muda com transição suave, ~400–800 ms).
- **Componentes mínimos:**
  - Botão (primário, secundário, perigo/Panic) e toggle on/off.
  - Slider de volume e chip de categoria.
  - Aba de Preset (normal, ativa, modificada).
  - Card de SFX (normal, disparado, favorito) e botão de Elemento.
  - Slot de Camada, stepper `+`/`−` de stat e tag de condição.
  - Painel recolhível e toast/aviso.

---

## 6. Estados obrigatórios (E6)

Áudio bloqueado (antes de "Iniciar Sessão") · Carregando biblioteca/asset · Asset ausente/corrompido · Zona sem faixas · Crossfade em andamento · Pausado · **Panic Mute ativo** · **Combate ativo** · Preset modificado (não salvo) · Recuperando sessão ("Retomar Sessão") · Salvando/salvo (autosave das notas).

---

## 7. Restrições e princípios

- **Alvos de clique ≥ 32 px** nos controles de sessão. Contraste de texto **WCAG AA**.
- **O Panic Mute fica sempre visível**, na mesma posição, e se distingue de qualquer outro botão.
- **Nada de modal** em ações de sessão ao vivo (`+`/`−` de stats, disparar SFX, trocar cena). Modais só para ações destrutivas ou de configuração.
- **Estado legível de relance** a ~60 cm: zona atual, combate, ambiente, preset ativo e mute.
- **Não copiar** a arte pintada nem os ícones do SoundTale (direitos autorais). Usar ícones livres (ex.: Lucide/Tabler), com estética de terminal sci-fi.
- Teclado fica para a Fase 2, mas **não impedir**: deixe espaço para mostrar a dica de atalho nos cards de SFX.

---

## 8. Fora do escopo do Designer (nesta etapa)

Layout mobile · Logotipo/branding final · Ilustrações · Curadoria de áudio · Motor de áudio.

---

## 9. Pontos de sincronia com o Arquiteto

1. **Após E2/E3 (wireframes v0):** passar ao Arquiteto a lista de **dados que cada tela precisa** (ex.: progresso do crossfade, nome da faixa, % de carregamento, lista de erros da biblioteca). O Arquiteto confirma se o motor/API expõe esses dados.
2. **Antes do E7:** alinhar a **estrutura de pastas do front-end** e a convenção de CSS (o protótipo vira código da M1).

---

## 10. Perguntas que o Designer deve responder (e registrar)

- As abas de Preset ficam no topo ou no rodapé?
- O Catálogo de Ambientes abre como overlay ou como drawer?
- Quantos SFX ficam visíveis sem scroll em 1366×768? (Meta: ≥ 12.)
- Como representar a "variante de estado da nave" (segmented control? ícones?)
- O mixer de canais fica sempre visível ou em um popover?
