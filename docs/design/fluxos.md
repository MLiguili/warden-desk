# E2 — Mapa de Telas, Fluxos e Contrato de Dados

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk — Sound Manager & Mothership Cockpit |
| **Entregável** | E2 (Etapa 1 — Fundação UX) |
| **Fonte da verdade** | [PRD v2](../PRD-v2-warden-desk.md) · [Briefing Designer](../handoff/01-briefing-designer.md) |
| **Sincronia técnica** | Inclui seção 5 para alinhamento com o Arquiteto ([Briefing Arquiteto](../handoff/02-briefing-arquiteto.md)) |

---

## 1. Arquitetura de Informação e Mapa de Telas

O Warden Desk é uma aplicação **single-cockpit**: o usuário nunca "navega para longe" do som. Todas as superfícies auxiliares abrem como **drawers**, **popovers** ou **modais** mantendo a **Topbar Global** (e especialmente o **Panic Mute**) sempre acessível ou visível.

```mermaid
flowchart LR
    INIT["T0. Iniciar / Retomar Sessão\n(Banner + Overlay leve sobre áudio bloqueado)"]
    COCKPIT["T1. Cockpit Principal\n(Topbar + Abas Preset + Sound Manager + Painel Warden)"]

    INIT -->|1 clique: destrava Web Audio| COCKPIT

    subgraph Superfícies_Ao_Vivo["Superfícies Ao Vivo (não bloqueiam Topbar / Panic)"]
        MIXER["T1a. Popover Mixer\n(Música / Ambiente / SFX / Master)"]
        AMB_CAT["T2. Catálogo de Ambientes\n(Drawer lateral esquerdo)"]
        LAYER_SEL["T3. Seletor de Camada\n(Popover / Drawer curto)"]
        PRESET_MGR["T4. Gestão de Presets\n(Menu de contexto da aba + Confirmação)"]
        WARDEN["T5. Painel Warden (Recolhível)\n• T5a Cena & História\n• T5b Tripulação\n• T5c Bestiário"]
    end

    subgraph Superfícies_Auxiliares["Superfícies Auxiliares (Pré/Pós-Sessão — Modal)"]
        LIB["T6. Biblioteca & Créditos\n(Validação de assets + Licenças CC-BY)"]
        CFG["T7. Configurações\n(Pasta de áudio, Crossfade, Ducking Stinger)"]
    end

    COCKPIT --- MIXER
    COCKPIT --- AMB_CAT
    COCKPIT --- LAYER_SEL
    COCKPIT --- PRESET_MGR
    COCKPIT --- WARDEN
    COCKPIT --> LIB
    COCKPIT --> CFG
```

---

## 2. Inventário de Telas e Superfícies

| ID | Superfície | Tipo | Quando abre | Regra crítica |
|---|---|---|---|---|
| **T0** | **Iniciar / Retomar Sessão** | Estado inicial integrado à Topbar + faixa de alerta não-destrutiva | Ao abrir o app ou após F5 (AudioContext suspenso) | Não esconde o cockpit! O Warden já vê seus presets, notas e tripulação; 1 clique em `INICIAR SESSÃO` (ou `RETOMAR SESSÃO`) destrava o áudio. |
| **T1** | **Cockpit Principal** | Tela base (100% viewport) | Sempre ativa | **Zero scroll** na área do Sound Manager em `1366×768` e `1920×1080`. |
| **T1a** | **Mixer de Canais** | Popover ancorado no botão `MIXER` da Topbar (ou barra fixa opcional em `1920×1080`) | 1 clique em `MIXER` | Sliders verticais/horizontais para **Música**, **Ambiente**, **SFX** e **Master** + mute individual por canal + medidor de nível. |
| **T2** | **Catálogo de Ambientes** | Drawer lateral esquerdo (`440px`) | 1 clique no card/botão do Ambiente atual | Categorias (*Nave*, *Estação*, *Superfície*, *Personalizado*, *Favoritos*), busca instantânea, indicador de variantes disponíveis por ambiente. Mantém Topbar e Panic Mute livres. |
| **T3** | **Seletor de Camada** | Drawer compacto / Popover (`380px`) | 1 clique em um slot de Camada vazio (`+ ADICIONAR CAMADA`) ou trocar loop | Lista de loops livres da biblioteca, filtro rápido e preview/aplicação imediata no slot escolhido (até 4 slots). |
| **T4** | **Gestão de Presets** | Abas fixas no topo + menu `⋮` na aba ativa | 1 clique em `+` (criar) ou `⋮` na aba | Ações: *Atualizar com estado atual* (pede confirmação), *Renomear* (inline), *Duplicar*, *Reordenar* (setas `←`/`→` ou drag), *Excluir* (pede confirmação). |
| **T5** | **Painel Warden** | Coluna direita recolhível (`340px` em 1366 / `420px` em 1920; `36px` recolhido) | Aberto por padrão; recolhe em 1 clique | 3 abas: **T5a Cena & História** (Objetivo, Ameaça/Clock, Notas com autosave), **T5b Tripulação** (CRUD + steppers `+`/`−` sem modal), **T5c Bestiário** (CRUD + busca). |
| **T6** | **Biblioteca & Créditos** | Modal largo (`760px`) | Clique em `BIBLIOTECA` na Topbar (ou badge de erro) | 2 abas: **Status da Biblioteca** (lista de assets válidos, ausentes ou corrompidos + botão revalidar) e **Créditos** (tabela autor/fonte/licença CC-BY + copiar Markdown). |
| **T7** | **Configurações** | Modal médio (`560px`) | Clique em `CONFIG` na Topbar | Pasta de áudio (leitura/config), duração do crossfade de música/ambiente (2–4 s), duração do crossfade de combate (≤ 1,5 s), toggle de ducking do Stinger (−6 dB / 2 s). |

---

## 3. Fluxos Detalhados das Interações-Chave

### 3.1 Fluxo de Gestão de Presets (T4)

```mermaid
flowchart TD
    A["Aba ativa: 01. DOCA"] -->|Warden muda Mood, Ambiente ou Camada| B["Aba ganha indicador ● (Modificado)"]
    B -->|Clica em outra aba: 02. CORREDOR| C["Aplica Preset 02 imediatamente (≤ 4s)\nSem modal bloqueante"]
    B -->|Clica em Atualizar na barra| D["Confirmação inline/modal:\n'Sobrescrever 01. DOCA com estado atual?'"]
    D -->|Confirmar| E["Salva snapshot no backend\nRemove marcador ● + Toast 'Preset atualizado'"]
    D -->|Cancelar| B
    A -->|Clica em +| F["Cria nova aba com estado atual\nFoco direto no nome (edição inline)"]
```

### 3.2 Fluxo de Seleção de Ambiente e Camadas (T2 / T3)

```mermaid
flowchart LR
    A["Bloco Ambiente no Cockpit"] -->|Clique em TROCAR| B["Drawer T2 abre à esquerda"]
    B -->|Filtra categoria / busca| C["Clica no Ambiente desejado"]
    C --> D["Crossfade 2–4s inicia\nAtualiza Variantes disponíveis e 5 Elementos\nDrawer fecha automaticamente"]
    A -->|Clique em + Camada (Slot 1–4)| E["Popover/Drawer T3 lista loops livres"]
    E -->|Seleciona loop| F["Loop entra no slot com ON + slider de volume\nFade-in 0,5s"]
```

### 3.3 Fluxo do Painel Warden — Tripulação sem Modal (T5b)

- Alterar **Health**, **Wounds** ou **Stress** (mínimo 2): clique direto em `−` / `+` no card do tripulante (alvo ≥ 32×32 px). Persiste via API em background sem travar a UI.
- Adicionar condição: input inline `+ tag` no rodapé do card (Enter adiciona; `×` na tag remove).
- Registrar **Último Pânico**: campo editável inline no card.
- **Criar / Editar metadados** (Nome, Classe, Max HP, Max Wounds) ou **Excluir tripulante**: apenas essas ações de cadastro usam formulário expansível no topo da aba ou modal de confirmação para exclusão.

---

## 4. Decisões de Design Registradas (Respostas à Seção 10 do Briefing)

| # | Pergunta do Briefing | Decisão | Justificativa de UX |
|---|---|---|---|
| **Q1** | As abas de Preset ficam no topo ou no rodapé? | **No topo**, em uma barra dedicada (`36px`) logo abaixo da Topbar Global. | Leitura natural de cima para baixo; evita cliques acidentais na barra de tarefas do Windows/Edge em notebooks `1366×768`; mantém o rodapé livre para o Stinger e a grade de SFX sem compressão. |
| **Q2** | O Catálogo de Ambientes abre como overlay ou como drawer? | **Drawer lateral esquerdo** (`440px`) sobre o Sound Manager, **abaixo da Topbar**. | Permite escolher ambiente sem perder acesso instantâneo ao **Panic Mute**, **Pausa** e **Master**, nem esconder completamente o contexto da cena. |
| **Q3** | Quantos SFX ficam visíveis sem scroll em `1366×768`? (Meta: ≥ 12) | **12 pads** com Painel Warden aberto (grade `4×3`) e **15 a 18 pads** com Painel recolhido (grade `5×3` ou `6×3`). | Comprovado matematicamente nos wireframes (E3) considerando viewport útil real do navegador (`1366×680`), mantendo alvos ≥ 32 px e barra do Stinger sempre visível. |
| **Q4** | Como representar a "variante de estado da nave"? | **Segmented control de 3 opções** com ícone + rótulo (`NORMAL` / `EMERGÊNCIA` / `SEM ENERGIA`), altura `34px`. | Permite ver os 3 estados e o ativo de relance a 60 cm; variantes inexistentes no ambiente atual ficam desabilitadas com opacidade reduzida e tooltip explicativo. |
| **Q5** | O mixer de canais fica sempre visível ou em um popover? | **Master sempre visível na Topbar + Popover de Mixer (1 clique)** para os 3 canais (Música, Ambiente, SFX). Em `1920×1080`, o popover pode ser fixado. | Em `1366×768` economiza espaço vertical crítico para garantir zero scroll no Sound Manager. O botão `MIXER` exibe mini-barras visuais dos 3 canais para leitura periférica mesmo fechado. |

---

## 5. Sincronia #1 com o Arquiteto — Dados e Eventos Necessários por Tela

> Conforme seção 9 do briefing, esta tabela lista tudo o que a interface precisa consumir do **Motor de Áudio (front-end)** e da **API (FastAPI)** para validação conjunta antes do E7.

### 5.1 Dados da API (HTTP JSON)

| Tela / Bloco | Dados necessários | Observação |
|---|---|---|
| **Topbar & Inicialização (T0/T1)** | `campaign` ativa, `session_state` salvo (último estado antes do F5), `library_health` (`total_assets`, `missing_count`, `corrupt_count`) | Permite restaurar UI em < 3 s (NF6) e mostrar badge se houver erro de asset. |
| **Abas de Preset (T4)** | Lista ordenada de `presets[]`: `id`, `name`, `order`, `mood_zone_id`, `combat_active`, `ambience_id`, `variant_id`, `intensity`, `elements_state`, `layers_state`, `volumes`, `objective`, `threat_clock` | Comparação entre estado atual e snapshot do preset ativo gera o flag `is_modified` (marcador `●`). |
| **Roda de Mood (T1)** | Lista das 9 `mood_zones[]`: `id`, `slug`, `label`, `track_count`, `has_tracks` | Se `track_count === 0`, a UI exibe aviso não bloqueante ao selecionar a zona. |
| **Ambiente & Catálogo (T1/T2)** | Lista de `ambiences[]`: `id`, `name`, `category`, `is_favorite`, `available_variants[]` (`normal`/`emergency`/`power_off`), `elements[]` (até 5, com `id`, `label`, `icon_key`) | `available_variants` controla quais segmentos do segmented control ficam habilitados. |
| **Camadas Livres (T1/T3)** | Lista de `layers[]` disponíveis na biblioteca (`id`, `name`, `tags`) + 4 slots no estado da sessão (`slot_index`, `layer_id`, `active`, `volume`) | — |
| **SFX & Stinger (T1)** | Lista de `sfx[]` (`id`, `name`, `category`, `is_favorite`, `duration_ms`, `shortcut_hint?`) + lista de `stingers[]` + `active_stinger_id` | `shortcut_hint` opcional/null no MVP, já reservado no layout para Fase 2. |
| **Painel Warden (T5)** | `session_notes` (texto + `updated_at`), `crew[]` (`id`, `name`, `class`, `hp`, `hp_max`, `wounds`, `wounds_max`, `stress`, `conditions[]`, `last_panic`), `bestiary[]` (`id`, `name`, `type`, `combat`, `instinct`, `hp`, `wounds`, `damage`, `tactics`, `notes`) | Autosave das notas com debounce ≤ 2 s retornando timestamp para estado `SALVO`. |
| **Biblioteca & Créditos (T6)** | `validation_report` (`assets[]` com `id`, `file_path`, `type`, `status: ok|missing|corrupt`, `error_msg`) + `credits[]` (`asset_name`, `author`, `source_url`, `license`) | Cumpre E3 e E4 do PRD. |
| **Configurações (T7)** | `audio_dir`, `crossfade_ms` (2000–4000), `combat_crossfade_ms` (≤ 1500), `stinger_duck_enabled`, `stinger_duck_db` (−6), `stinger_duck_ms` (2000) | — |

### 5.2 Eventos em Tempo Real do Motor de Áudio (Front-end)

| Evento do Motor | Payload esperado pela UI | Uso na Interface |
|---|---|---|
| `audioStateChanged` | `{ state: "locked" \| "loading" \| "ready" \| "paused" \| "panic_muted" }` | Atualiza CTA `INICIAR SESSÃO`, indicador de Pausa e estado visual de Panic Mute. |
| `loadingProgress` | `{ loaded: number, total: number, percent: number, currentAsset?: string }` | Barra de progresso fina na Topbar durante pré-carregamento da biblioteca/preset. |
| `zoneChanged` | `{ zoneId: string, previousZoneId: string, combatActive: boolean }` | Atualiza rótulo da Roda, trava visual em Combate e dispara transição do `--accent-mood`. |
| `trackChanged` | `{ trackId: string, trackTitle: string, zoneId: string }` | Exibe nome da faixa atual de forma secundária abaixo da zona ativa. |
| `crossfadeProgress` | `{ channel: "music" \| "ambience", active: boolean, progress: 0..1, targetLabel: string }` | Alimenta o anel/barra discreta de crossfade em andamento (2–4 s). |
| `sfxTriggered` | `{ sfxId: string, activeVoices: number, isStinger: boolean }` | Animação de disparo no pad/stinger e atualização do rótulo "Último disparado". |
| `assetError` | `{ assetId: string, filePath: string, reason: "missing" \| "decode_error" }` | Exibe toast não bloqueante e incrementa badge de alerta em Biblioteca. |
| `channelLevels` *(opcional)* | `{ music: 0..1, ambience: 0..1, sfx: 0..1, master: 0..1 }` | Mini-medidores VU no botão `MIXER` e nos sliders (degradação graciosa se não emitido). |
