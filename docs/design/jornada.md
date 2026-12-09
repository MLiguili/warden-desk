# E1 — Jornada do Warden (Pré-Sessão → Ao Vivo → Pós-Sessão)

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk — Sound Manager & Mothership Cockpit |
| **Entregável** | E1 (Etapa 1 — Fundação UX) |
| **Fonte da verdade** | [PRD v2](../PRD-v2-warden-desk.md) · [Briefing Designer](../handoff/01-briefing-designer.md) |
| **Contexto de uso** | Mesa presencial de *Mothership*, pouca luz, notebook (≥ 1366×768), operação por atenção periférica |

---

## 1. Macro-Jornada da Sessão

```mermaid
journey
    title Jornada do Warden — Uma Sessão Completa de Mothership
    section 1. Pré-Sessão (15–30 min antes)
      Abrir app e validar biblioteca: 4: Warden
      Ajustar/criar Presets de Cena: 5: Warden
      Revisar Tripulação e Bestiário: 4: Warden
      Testar volume nas caixas da mesa: 5: Warden
    section 2. Início da Mesa (0–2 min)
      Clicar em Iniciar Sessão (destravar áudio): 5: Warden
      Ativar Preset 01 (Cena de abertura): 5: Warden
    section 3. Sessão Ao Vivo (3–4 h)
      Modular clima na Roda de Mood: 5: Warden
      Disparar SFX e Stingers no timing da fala: 5: Warden
      Alterar variante da nave e elementos: 4: Warden
      Entrar e sair do Modo Combate: 5: Warden
      Atualizar Stress/HP/Wounds da tripulação: 4: Warden
      Acionar Panic Mute em interrupção: 5: Warden
      Recuperar após F5 acidental: 4: Warden
    section 4. Pós-Sessão (5–10 min)
      Pausar ou silenciar áudio gradualmente: 5: Warden
      Revisar notas salvas automaticamente: 5: Warden
      Atualizar estado final da tripulação: 4: Warden
      Consultar créditos CC (se gravado/stream): 4: Warden
```

---

## 2. Fluxo Detalhado por Fase

### Fase 1 — Pré-Sessão (Preparação)

**Objetivo do Warden:** deixar o cockpit "armado" antes dos jogadores chegarem, para não precisar procurar arquivos durante o jogo.

| Passo | Ação do Warden | Resposta da Interface | Regra de UX |
|---|---|---|---|
| 1.1 | Abre `localhost` no Chrome/Edge | Carrega campanha ativa; barra superior exibe estado **ÁUDIO BLOQUEADO** com CTA principal `INICIAR SESSÃO`. | Se houver assets ausentes/corrompidos na validação do manifest, exibe badge discreto de alerta em **Biblioteca** sem travar o app. |
| 1.2 | Verifica/ajusta **Presets de Cena** | Clica em `+` na barra de abas para criar presets (ex.: `01. DOCA`, `02. DUTOS`, `03. REATOR`). Configura Mood, Ambiente, Variante, Elementos, Camadas, Objetivo e Ameaça/Clock. | Presets são abas sempre visíveis. Salvar atualização sobre preset existente exige confirmação inline/modal leve. |
| 1.3 | Confere **Tripulação** e **Bestiário** | Abre o Painel do Warden à direita; verifica HP, Wounds, Stress (mín. 2) e criaturas da sessão. | Painel lateral nunca disputa espaço com o Sound Manager e pode ser recolhido depois. |
| 1.4 | Faz checagem de som | Clica em `INICIAR SESSÃO`, ajusta volumes no Mixer (Música / Ambiente / SFX / Master) e testa 1 SFX + Stinger. | Master sempre acessível; canais individuais a 1 clique no popover do Mixer. |

---

### Fase 2 — Ao Vivo (Operação por Atenção Periférica)

**Objetivo do Warden:** manter o ritmo de horror/tensão olhando a tela por **1–2 segundos** entre falas, a ~60 cm de distância, em ambiente escuro.

```mermaid
flowchart TD
    A["Áudio Bloqueado"] -->|1 clique: INICIAR SESSÃO| B["Cockpit Ativo (Cena 01)"]
    B -->|1 clique na aba| C["Troca de Preset (crossfade ≤ 4s)"]
    B -->|Arrasta/clica na Roda| D["Troca de Zona de Mood (confirma ao soltar ou 600ms parado)"]
    B -->|1 clique: MODO COMBATE| E["Combate Ativo (≤ 1,5s, tema vermelho, roda travada)"]
    E -->|1 clique: SAIR DE COMBATE| B
    B -->|1 clique em pad / Stinger| F["SFX sobreposto (< 50ms) sem cortar trilha"]
    B -->|1 clique: Variante / Elemento / Camada| G["Modula Ambiente (fade 0,5–4s)"]
    B -->|1 clique: + / − na Tripulação| H["Atualiza HP / Wounds / Stress (sem modal)"]
    B -->|Interrupção na mesa: PANIC MUTE| I["Silêncio total (≤ 100ms, alerta visual)"]
    I -->|1 clique: RETOMAR| B
    B -.->|F5 acidental| J["Estado restaurado (< 3s) + CTA RETOMAR SESSÃO"]
    J -->|1 clique| B
```

#### Cenas Críticas Ao Vivo

1. **Troca de Cena (1 clique, ≤ 4 s)**
   - Warden clica na aba `02. CORREDOR ESCURO`.
   - Se a cena atual tiver alterações manuais não salvas, a aba anterior já exibia o marcador `●` (modificado), mas a troca de aba **não abre modal de bloqueio** (troca imediata; o Warden pode optar por atualizar antes se quiser).
   - Música, Ambiente, Variante, Elementos, Camadas e Objetivo/Ameaça do painel lateral atualizam em conjunto. Indicador discreto de crossfade aparece junto à Roda/Ambiente durante os 2–4 s.

2. **Mudança Gradual de Clima (Roda de Mood)**
   - Os jogadores encontram um corpo no corredor. O Warden clica ou arrasta o puck de *Mistério* para *Horror*.
   - Enquanto arrasta, a zona sob o cursor aparece como **pendente** (contorno tracejado/preview) sem cortar a música atual.
   - Ao **soltar** (ou após **600 ms parado**), a zona é confirmada: inicia crossfade de 2–4 s e o acento dinâmico da UI transita suavemente (~600 ms) para a cor de *Horror*.

3. **Entrada e Saída de Combate (1 clique, ≤ 1,5 s)**
   - A criatura salta do duto. O Warden clica no botão dedicado `COMBATE` junto à Roda.
   - Em ≤ 1,5 s entra a playlist de combate; a Roda fica **travada** com overlay de bloqueio + texto `COMBATE ATIVO`, o acento global vira vermelho crítico e uma faixa de perigo discreta sinaliza o modo.
   - Ao fim do combate, 1 clique em `SAIR DO COMBATE` devolve a música para a **zona anterior** (ex.: *Horror*) com crossfade suave.

4. **Escalada Ambiental (Nave em Crise)**
   - O alarme da nave dispara: Warden clica no segmento `EMERGÊNCIA` da Variante de Ambiente, liga o elemento contextual `FAÍSCAS` e dispara o botão `⚡ STINGER` (com duck opcional de −6 dB na música por 2 s). Tudo sem sair da tela principal.

5. **Panic Mute (Interrupção / Pausa de Emergência)**
   - Alguém bate à porta, telefone toca ou há dúvida de regra fora do jogo.
   - O Warden bate o olho no canto superior direito (posição fixa, nunca muda) e clica em `PANIC MUTE`.
   - Silêncio em ≤ 100 ms; botão pulsa em vermelho sólido + barra de status exibe `SILENCIADO — PANIC MUTE`. Novo clique retoma tudo com fade-in de 1 s.

6. **Apoio Rápido de Mesa (Sem Sair do Som)**
   - Um tripulante falha no teste de Medo: Warden clica em `+1` em **Stress** e adiciona tag `Abalado` + texto do último Pânico direto no card, sem nenhum modal.
   - Se precisar de mais pads de SFX na tela, recolhe o Painel do Warden em 1 clique.

7. **Recuperação de F5 / Queda de Aba**
   - Navegador recarrega por acidente. Em < 3 s o estado (preset ativo, mood, ambiente, camadas, volumes, notas) volta restaurado visualmente, mas o navegador bloqueia autoplay.
   - Um banner/CTA de destaque exibe `SESSÃO RECUPERADA — CLIQUE PARA RETOMAR ÁUDIO` no mesmo lugar do `INICIAR SESSÃO`. 1 clique devolve o som exatamente onde estava.

---

### Fase 3 — Pós-Sessão (Encerramento)

**Objetivo do Warden:** encerrar sem esforço extra, garantindo que o estado da campanha fique pronto para a próxima mesa.

| Passo | Ação do Warden | Resposta da Interface | Regra de UX |
|---|---|---|---|
| 3.1 | Clica em `PAUSA` (ou move Roda para `SILÊNCIO`) | Fade-out suave de 0,5 s (ou crossfade para silêncio). | Sem corte seco. |
| 3.2 | Finaliza anotações rápidas na aba **Cena & História** | Indicador `SALVO` confirma autosave (≤ 2 s após parar de digitar). | Zero botão "Salvar notas" obrigatório. |
| 3.3 | Confere estado final dos tripulantes (Wounds/Stress remanescentes) | Alterações já persistidas a cada clique em `+`/`−`. | — |
| 3.4 | (Opcional) Abre **Biblioteca / Créditos** | Visualiza lista consolidada de autor, fonte e licença CC-BY para atribuição. | Botão de copiar créditos em texto/Markdown. |

---

## 3. Pontos de Atenção Ergônomicos (Resumo para UI)

- **Leitura a 60 cm em sala escura:** fundo escuro profundo (`#090b0d`), contraste WCAG AA no texto, e **redundância visual** (nunca depender só de cor para indicar Combate, Panic, Zona ativa ou Preset modificado — sempre combinar cor + rótulo + forma/ícone).
- **Orçamento de cliques:** todas as ações da Fase 2 levam **1 clique** (exceto buscar um SFX específico por texto ou trocar um ambiente no catálogo, que levam 2).
- **Zero modal ao vivo:** modais só existem para ações destrutivas (excluir preset/tripulante/criatura, sobrescrever preset) ou telas auxiliares (Configurações, Biblioteca/Créditos).
