# PRD v2 — Warden Desk (Sound Manager & Mothership Cockpit)

| Campo | Valor |
|---|---|
| **Versão** | 2.0 (substitui o *PRD & Handoff v1*) |
| **Status** | ✅ MVP entregue (`v0.7`) — pronto para Sessão Piloto e validação `NF5` |
| **Dono do produto** | Marcel (Warden e desenvolvedor) |
| **Referências** | Interação: SoundTale 2.1.6 (`docs/Screenrecorder-2026-12-08-18-48-19-830.mp4`) · Identidade visual: `docs/warden-sound-cockpit.html` |
| **Stack alvo** | FastAPI (Python) + HTML/CSS/JS, rodando em `localhost` |

---

## 1. Visão, problema e contexto

**Visão:** um cockpit único para o Warden de *Mothership*, que junta trilha e ambientação sci-fi controladas em poucos cliques (no modelo de interação do SoundTale) com o apoio de mesa: cena, tripulação e bestiário.

**Problema:** durante a sessão, o Warden alterna entre players de música/SFX, notas e fichas. Cada troca de ferramenta quebra o ritmo de tensão da mesa.

**Contexto de uso (decidido):**
- **Mesa presencial.** O som sai das caixas ligadas ao notebook do Warden.
- **Aplicação local** (`localhost`), **um usuário só, sem login.**
- **Projeto pessoal**, desenvolvido por uma pessoa com apoio de IA nas horas vagas. Por isso o processo é enxuto e as milestones são curtas.
- Tela-alvo: **notebook, a partir de 1366×768**, navegador Chrome/Edge.
- Conteúdo sonoro vem de **fontes gratuitas/CC**, curadas pelo próprio usuário.

**Prioridades:** #1 Sound Manager · #2 Apoio do Warden.

---

## 2. Glossário e modelo de domínio

| Termo | Definição |
|---|---|
| **Canal** | Barramento de áudio com volume próprio: **Música**, **Ambiente**, **SFX**. Todos passam pelo **Master**. |
| **Roda de Mood** | Controle circular dividido em **Zonas de Mood**. A posição do cursor define a zona ativa. |
| **Zona de Mood** | Região nomeada da roda (ex.: *Paranoia*), ligada a uma **playlist** de faixas musicais. |
| **Modo Combate** | Estado que substitui a música da zona por uma playlist de combate e trava a roda. Ao sair, a música volta para a zona anterior. |
| **Ambiente** | Paisagem sonora base em loop (ex.: *Cargueiro Industrial*), com **Variantes**, **Elementos** e **Intensidade**. |
| **Variante** | Versão do ambiente conforme o estado da nave: *Normal*, *Emergência*, *Sem Energia*. |
| **Elemento** | Loop contextual de um ambiente específico (até 5), ligado/desligado individualmente. Ex.: *Vapor*, *Faíscas*, *Passos no metal*. |
| **Camada** | Loop livre, independente do ambiente (ex.: *Estática de Rádio*), adicionado em um slot com volume próprio. |
| **SFX / Som Único** | Som curto disparado por cima de tudo, sem interromper nada. |
| **Stinger** | SFX de destaque para picos de tensão, com botão dedicado. |
| **Preset de Cena** | Fotografia salva do estado sonoro + contexto da cena, aplicada em 1 clique a partir de abas. |
| **Campanha** | Agrupa presets, tripulação e notas. O MVP tem 1 campanha ativa. |

```mermaid
erDiagram
    CAMPANHA ||--o{ PRESET_CENA : possui
    CAMPANHA ||--o{ TRIPULANTE : possui
    CAMPANHA ||--o{ NOTA_SESSAO : possui
    CRIATURA }o--|| BESTIARIO_GLOBAL : pertence
    ZONA_MOOD ||--o{ FAIXA_MUSICA : playlist
    AMBIENTE ||--|{ VARIANTE : tem
    AMBIENTE ||--o{ ELEMENTO : tem
    PRESET_CENA }o--|| ZONA_MOOD : usa
    PRESET_CENA }o--|| AMBIENTE : usa
    PRESET_CENA }o--o{ CAMADA : usa
    AUDIO_ASSET ||--o{ FAIXA_MUSICA : arquivo
    AUDIO_ASSET ||--o{ SFX : arquivo
```

> Toda mídia é um **AudioAsset** (arquivo + tipo + tags + metadados de licença). Os arquivos de áudio **ficam fora do Git**, em uma pasta configurável.

---

## 3. Decisões de produto registradas

| # | Decisão | Status |
|---|---|---|
| DP1 | Música por **zonas** (playlist por zona + crossfade). Blend contínuo fica para a Fase 2. | ✅ Aprovada |
| DP2 | 8 zonas na borda + 1 central (lista na seção 4.1) | ✅ Aprovada (provisória, revisar após piloto) |
| DP3 | **Modo Combate** entra no MVP | ✅ Aprovada |
| DP4 | 3 canais (Música / Ambiente / SFX) + Master + Panic Mute | ✅ Aprovada |
| DP5 | Ambiente com Variantes de estado da nave + Elementos + Camadas livres | ✅ Aprovada |
| DP6 | Presets de Cena como **abas sempre visíveis** | ✅ Aprovada |
| DP7 | Tema dinâmico: o acento da UI segue o mood/combate | ✅ Aprovada |
| DP8 | Sound Manager é a área principal; o painel do Warden é lateral e recolhível | ✅ Aprovada |
| DP9 | Ficha enxuta: Health/Max, Wounds, Stress, condições livres + resultado de Pânico | ✅ Aprovada |
| DP10 | Atalhos de teclado (previstos para Fase 2, **antecipados e entregues na `v0.7` — Issue `#6`**) | ✅ Entregue |
| DP11 | Identidade visual vem do mockup HTML; o modelo de interação vem do SoundTale | ✅ Aprovada |

---

## 4. Requisitos funcionais (MVP) — histórias e critérios de aceite

### 4.1 Épico A — Música (Roda de Mood + Combate)

**Zonas propostas (DP2):**
borda (sentido horário a partir do topo): *Rotina* · *Mistério* · *Caçada/Tenso* · *Pânico/Crise* · *Horror/Arrepiante* · *Tragédia/Perda* · *Isolamento* · *Paranoia*; centro: *Silêncio/Neutro* (sem música ou drone mínimo).

- **A1. Selecionar mood** — *Como Warden, quero clicar ou arrastar na roda para trocar o clima musical sem pensar em arquivos.*
  - Dado que a música está tocando, quando solto o cursor em outra zona, então a faixa atual faz fade-out e uma faixa da nova zona faz fade-in em **2–4 s** (configurável), sem silêncio nem corte.
  - Enquanto o cursor é **arrastado**, a troca só acontece ao **soltar** ou após **≥ 600 ms parado** na zona, para não disparar crossfades em sequência.
  - O nome da zona ativa aparece em destaque.
- **A2. Playlist por zona** — Ao fim de uma faixa, a próxima da mesma zona entra com crossfade (ordem aleatória, sem repetir a anterior). Uma zona sem faixas mostra aviso, e a música atual continua tocando.
- **A3. Modo Combate** — *Como Warden, quero entrar em combate com 1 clique.*
  - Ao ativar: crossfade de **≤ 1,5 s** para a playlist de combate, roda travada e visualmente "alertada", tema em vermelho.
  - Ao desativar: volta para a zona anterior com crossfade.
- **A4. Tema dinâmico (DP7)** — A cor de acento da interface muda conforme a zona ou o combate, com transição suave.

### 4.2 Épico B — Ambiente, Elementos e Camadas

- **B1. Escolher ambiente** — Catálogo com categorias (*Nave*, *Estação*, *Superfície*, *Personalizado*, *Favoritos*), busca e miniatura/ícone. A troca de ambiente faz crossfade de 2–4 s.
- **B2. Variante de estado da nave** — Alternar *Normal / Emergência / Sem Energia* faz crossfade entre os loops da variante. Se o ambiente não tiver aquela variante, o controle fica desabilitado.
- **B3. Intensidade** — O slider ajusta o ganho do ambiente base e dos elementos (0–100%).
- **B4. Elementos contextuais** — Até 5 botões, que mudam conforme o ambiente. Cada um liga/desliga com fade de ~0,5 s.
- **B5. Camadas livres** — Até 4 slots: escolher um loop da biblioteca, com volume próprio e liga/desliga.
- **B6. Loops sem emenda** — Nenhum loop pode ter gap ou clique audível no ponto de repetição.

### 4.3 Épico C — Sons Únicos (SFX) e Stinger

- **C1. Disparo** — Clicar dispara o som em **< 50 ms**. Vários SFX podem tocar ao mesmo tempo (até 8 vozes) sem afetar Música e Ambiente.
- **C2. Organizar** — Categorias (*Nave/Mecânica*, *Alerta/Combate*, *Criatura/Terror*, *Humano*, *Ambiente*), busca instantânea e filtro de favoritos (marcar com ★).
- **C3. Stinger** — Botão de destaque, sempre visível, que dispara o stinger configurado. Opcionalmente, *duck* da música em −6 dB por 2 s.
- **C4. Volume do canal SFX** independente.

### 4.4 Épico D — Controles globais e Presets de Cena

- **D1. Iniciar sessão** — Um botão "Iniciar Sessão" destrava o áudio, exigência de *autoplay* do navegador. Sem ele, os controles avisam que o áudio está bloqueado.
- **D2. Mixer** — Volumes de Música, Ambiente, SFX e Master.
- **D3. Pausa global** — *(Removido na `v0.5` / Issue `#16` pelo princípio KISS: consolidado em **`PANIC MUTE`** para evitar redundância na Topbar.)*
- **D4. Panic Mute** — Silencia tudo em **≤ 100 ms**. Ao clicar de novo, retoma de onde parou, com fade-in de 1 s. Fica sempre visível e com destaque.
- **D5. Presets de Cena** — Abas sempre visíveis (com `+` para criar e ações de renomear, reordenar, duplicar e excluir).
  - Cada preset salva: zona de mood, combate on/off, ambiente, variante, intensidade, elementos, camadas, volumes dos canais, **objetivo** e **ameaça/clock** da cena.
  - Ao clicar na aba, todos os itens são aplicados com crossfade em ≤ 4 s.
  - "Atualizar preset com o estado atual" exige confirmação.
- **D6. Recuperar estado** — Após F5 ou reabertura, o último estado é restaurado. O áudio volta depois de um clique em "Retomar Sessão".

### 4.5 Épico E — Biblioteca de Áudio

- **E1. Pasta configurável** — O backend lê os áudios de um diretório configurado (fora do repositório).
- **E2. Catálogo (manifest)** — Arquivo `library.yaml`/JSON (ou cadastro via UI na M2) com: id, arquivo, tipo (*music, ambience, variant, element, layer, sfx, stinger*), zona/categoria, tags, **autor, fonte (URL), licença**.
- **E3. Créditos** — Tela "Créditos" gerada a partir do catálogo, para cumprir licenças CC-BY.
- **E4. Validação** — Ao iniciar, o app lista assets ausentes ou corrompidos sem travar.

### 4.6 Épico F — Apoio do Warden (painel lateral recolhível)

- **F1. Cena & História** — Objetivo e ameaça/clock (vêm do preset ativo e podem ser editados) + **notas da sessão** (por sessão, com autosave em ≤ 2 s).
- **F2. Tripulação (DP9)** — CRUD de tripulantes: nome, classe, Health/Max, Wounds/Max, Stress (mínimo 2), condições como tags livres e **último resultado de Pânico** (texto). Botões `+`/`−` com 1 clique, sem modal.
- **F3. Bestiário** — CRUD e busca de criaturas: nome, tipo, Combat, Instinct, Health/Wounds, Dano, comportamento tático e notas. **Não vem com conteúdo oficial pré-carregado** (direitos autorais).
- **F4.** O painel pode ser recolhido para dar mais espaço ao Sound Manager.

---

## 5. Requisitos não funcionais

| ID | Requisito | Meta |
|---|---|---|
| NF1 | Latência do SFX (clique → som) | < 50 ms (assets pré-carregados) |
| NF2 | Crossfade música/ambiente | 2–4 s, sem gap, clique ou queda de volume perceptível |
| NF3 | Polifonia sem estalos | 2 de música (no crossfade) + 2 de ambiente + 5 elementos + 4 camadas + 8 SFX |
| NF4 | Panic Mute | ≤ 100 ms |
| NF5 | Sessão longa | 4 h contínuas sem vazamento de memória ou degradação |
| NF6 | Recuperação | Estado restaurado em < 3 s após reload |
| NF7 | Ergonomia | Tema escuro de alto contraste (WCAG AA para texto) e alvos de clique ≥ 32 px nos controles de sessão |
| NF8 | Plataforma | Chrome/Edge desktop, a partir de 1366×768 |
| NF9 | Loudness | Assets normalizados para um alvo comum (ex.: −16 LUFS música/ambiente) e documentado |

---

## 6. Plano de conteúdo (pré-requisito do MVP)

> O kit mínimo é **tarefa do Marcel** e acontece na M0, em paralelo ao spike técnico.

| Tipo | Quantidade mínima |
|---|---|
| Faixas de música | 9 zonas × 2 = 18 + 2 de combate |
| Ambientes | 3 (cada um com ≥ 1 variante extra) |
| Elementos | 3 por ambiente ≈ 9 |
| Camadas livres | 3 |
| SFX | 15 + 2 stingers |

- Fontes sugeridas: Freesound (CC0/CC-BY), Tabletop Audio (uso pessoal), OpenGameArt, Pixabay.
- **Registrar licença, autor e URL de cada arquivo** no catálogo.
- **Não versionar áudio no Git.**

---

## 7. Roadmap

| Milestone | Objetivo | Entregáveis | Duração-alvo |
|---|---|---|---|
| **M0 — Fundação** | Reduzir os riscos de conteúdo e de áudio | Kit mínimo de áudio + catálogo; **spike de Web Audio** (crossfade, loops sem emenda, pool de SFX, memória); ADRs do Arquiteto; wireframes do Designer; repositório estruturado | 1–2 semanas |
| **M1 — Som contínuo** | Música e ambiente reais tocando | Épico A (roda + combate + tema), Épico B, mixer, pausa, Panic, Iniciar Sessão, biblioteca via manifest | 2 semanas |
| **M2 — Sessão sonora completa** | Fluxo completo de som em sessão | Épico C (SFX + Stinger), Presets de Cena, persistência + recuperação de estado, créditos, validação da biblioteca | 2 semanas |
| **M3 — Apoio do Warden + piloto** | Uso real em mesa | Épico F + **sessão piloto real** + backlog da Fase 2 | 1–2 semanas |
| **Fase 2** | Evolução | Atalhos de teclado, blend contínuo de stems, eventos ambientais aleatórios, controle via celular na LAN, importação/exportação em Markdown, empacotamento Desktop | — |

---

## 8. Métricas de sucesso do MVP

1. Sessão piloto de **≥ 3 h** sem abrir outra ferramenta de áudio.
2. **0 falhas de áudio** percebidas pelos jogadores (silêncio inesperado, corte seco, estalo).
3. Trocar de cena completa em **1 clique / ≤ 4 s**.
4. Entrar em combate em **1 clique / ≤ 1,5 s**.
5. Feedback do Warden e dos jogadores registrado após a sessão.

---

## 9. Fora de escopo (MVP)

DAW/editor de ondas · síntese procedural · portal multiplayer · login/nuvem · roteamento para múltiplas saídas físicas · conteúdo oficial de Mothership · atalhos de teclado (Fase 2) · blend contínuo de stems (Fase 2).

---

## 10. Riscos

| Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|
| Kit de áudio CC insuficiente ou heterogêneo | Alta | Alto | M0 dedicada, normalização de loudness, alvo mínimo realista |
| Web Audio engasga com muitas vozes ou em sessão longa | Média | Alto | Spike na M0 + teste de 4 h (NF5) |
| Loops com emenda audível | Alta | Médio | Curadoria + crossfade interno no loop, se necessário |
| Scope creep na Frente Warden (virar um VTT) | Média | Médio | Escopo travado em "consulta rápida" |
| Pouco tempo disponível (projeto de hobby) | Alta | Médio | Milestones curtas, cada uma terminando em algo usável |

---

## 11. Próximos handoffs

1. **PM → Designer:** briefing de UX/UI (fluxos, wireframes, design system, roda, estados).
2. **PM → Arquiteto:** briefing técnico (ADRs, motor de áudio, catálogo, API, modelo de dados, spike).
3. **Arquiteto + Designer → Tech Lead:** quebra em tarefas, padrões, DoR/DoD.

*(Os briefings serão documentos separados em `docs/handoff/`.)*
