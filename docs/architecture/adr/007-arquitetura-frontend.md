# ADR-007: Arquitetura do Front-end

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM · Designer |
| **Relacionados** | ADR-001, ADR-003, ADR-006 |

## Contexto

O front-end roda em Chrome/Edge desktop (≥ 1366×768), desenvolvido por 1 pessoa com apoio de IA, com forte preferência do PM por **nenhuma etapa de build** (sem Webpack/Vite/Node obrigatório para rodar o app). Além disso, o protótipo hi-fi estático do Designer (`tokens.css` + HTML/CSS) será a base direta da M1.

## Opções Consideradas

1. **Vanilla JS com ES Modules nativos (`<script type="module">`) + EventTarget reativo**
   - Zero dependências externas, zero etapa de build, debug direto no DevTools do Chrome.
   - Total controle sobre Canvas/SVG da Roda de Mood, Web Audio API e transições CSS.
   - Compatibilidade direta com o protótipo HTML/CSS do Designer.
2. **Preact + HTM ou Lit via ESM local (vendored sem build)**
   - Facilita listas dinâmicas, porém introduz sintaxe própria (tagged templates) e mais uma camada de abstração sobre o DOM que o Designer entregará em HTML puro.
3. **React/Vue/Svelte com Vite**
   - Excelente ergonomia em equipes grandes, mas viola a restrição de simplicidade/sem build e adiciona toolchain Node.js ao fluxo diário de um projeto Python local.

## Decisão

Adotar a **Opção 1**: **Vanilla JavaScript (ES2022+ via ES Modules nativos)** sem etapa de build, com arquitetura modular baseada em fluxo unidirecional de dados (`UI → StateStore → AudioEngine / ApiClient → Eventos → UI`) e CSS organizado por tokens.

### Estrutura de Pastas (`web/`)
```text
web/
├── index.html                  # Shell único do Cockpit
├── css/
│   ├── tokens.css              # Design System v0 do Designer (:root + paletas por mood)
│   ├── layout.css              # Grid 1366x768+ (Sound Manager + Painel Warden recolhível)
│   └── components.css          # Botões, sliders, abas de preset, cards SFX, toasts
└── js/
    ├── main.js                 # Bootstrap: carrega biblioteca + estado e conecta módulos
    ├── api-client.js           # Wrapper tipado (JSDoc) para chamadas REST /api/*
    ├── state-store.js          # Estado central (EventTarget) + sync com backend (ADR-006)
    ├── audio-engine/
    │   ├── index.js            # Fachada pública AudioEngine (EventTarget)
    │   ├── buffer-cache.js     # Cache LRU de AudioBuffers com teto de 256 MB
    │   ├── music-deck.js       # Decks A/B streaming + crossfade equal-power + playlist
    │   ├── ambience-mixer.js   # Ambiente base, variantes, intensidade, 5 elementos, 4 camadas
    │   └── sfx-pool.js         # Pool de 8 vozes one-shot + Stinger com ducking
    └── ui/
        ├── mood-wheel.js       # Roda SVG/Canvas (8 setores + centro + debounce 600ms + combate)
        ├── ambience-panel.js   # Variantes, intensidade, elementos, camadas, catálogo
        ├── sfx-panel.js        # Busca, categorias, favoritos, disparo e Stinger
        ├── preset-tabs.js      # Abas de Preset de Cena + indicador "modificado"
        ├── mixer-bar.js        # Master, canais, Pausa, Panic Mute, Iniciar/Retomar Sessão
        ├── warden-panel.js     # Painel lateral recolhível (Cena/Notas, Tripulação, Bestiário)
        └── modals.js           # Créditos, Validação da biblioteca, Confirmações destrutivas
```

### Contrato de Eventos do Motor de Áudio (Sincronia com Designer)
O `AudioEngine` herda de `EventTarget` e emite eventos padronizados para a UI reagir sem acoplamento:
- `engine:lockChanged` — `{ locked: boolean }` (antes/depois de "Iniciar/Retomar Sessão")
- `engine:loadingProgress` — `{ phase: 'sfx' | 'asset', loaded: number, total: number, percent: number }`
- `engine:zoneChanged` — `{ zoneId: string, combatMode: boolean, pending: boolean }`
- `engine:trackChanged` — `{ trackId: string, title: string, zoneId: string, author: string }`
- `engine:crossfadeProgress` — `{ channel: 'music' | 'ambience', progress: number, active: boolean }`
- `engine:sfxTriggered` — `{ assetId: string, title: string, isStinger: boolean, duckApplied: boolean }` (além disso, `AudioEngine.triggerSfx(assetId)` retorna síncrono `{ ok, assetId, title, isStinger, latencyMs }` para feedback imediato de 220 ms no pad)
- `engine:assetError` — `{ assetId: string, reason: string }`
- `engine:stateChanged` — `{ paused: boolean, panicMuted: boolean }`

### Estados Efêmeros de UI no `StateStore` (Alinhamento com Designer)
Além do snapshot persistido no backend (ADR-006), o `StateStore` mantém os estados locais de interface:
- `wardenPanelOpen: boolean`
- `activeWardenTab: "scene" | "crew" | "bestiary"`
- `openOverlay: "none" | "ambience_drawer" | "layer_drawer" | "mixer_popover" | "library_modal" | "config_modal" | "confirm_preset_modal"`
- `editingLayerSlot: 1 | 2 | 3 | 4 | null`
- `sfxCategoryFilter: string`
- `sfxSearchQuery: string`

### Convenção CSS (Sincronia com Designer)
- Todos os tokens vivem em `web/css/tokens.css`, partindo do `:root` do mockup (`--bg-void`, `--bg-panel`, `--accent-amber`, etc.).
- O tema dinâmico (DP7) funciona via atributo no `<body>`: `data-mood="paranoia"` e `data-combat="true"`, que sobrescrevem `--accent-mood` e `--accent-mood-dim` com `transition: 500ms ease`.

## Consequências

- **Positivas:** Zero build, zero `node_modules` em runtime, recarregamento instantâneo no navegador, código 100% inspecionável, integração direta com o protótipo do Designer.
- **Negativas / Trade-offs:** Atualizações de DOM precisam ser escritas de forma disciplinada (componentes pequenos que atualizam apenas seus nós, evitando `innerHTML` destrutivo em sliders ou inputs com foco).
