# Arquitetura do Sistema — Warden Desk (Visão Geral)

Este documento reúne a visão arquitetural de alto nível (C4 Nível 2), o diagrama do grafo Web Audio, a matriz de tratamento de riscos técnicos e os pontos de sincronia com o Designer.

---

## 1. Diagrama de Componentes (C4 — Nível 2)

```mermaid
flowchart TB
    Warden["Warden (Mesa Presencial)<br/>Chrome / Edge Desktop >= 1366x768"]

    subgraph Browser["Navegador — Front-end Estático (Vanilla ES Modules, sem build)"]
        UI["UI Cockpit (ui/*)<br/>Roda de Mood, Ambiente, SFX,<br/>Presets, Painel Warden"]
        Store["StateStore (state-store.js)<br/>Estado reativo + Sync debounce"]
        ApiClient["ApiClient (api-client.js)<br/>REST JSON client"]
        AudioEngine["AudioEngine (audio-engine/*)<br/>Web Audio API + LRU Cache 256 MB"]
    end

    subgraph Backend["Backend Local — FastAPI (localhost:8420)"]
        ApiLayer["Camada HTTP (app/api/*)<br/>health, config, library, presets,<br/>session, media, warden"]
        CatalogSvc["CatalogService<br/>Parser + Validador library.yaml"]
        MediaSvc["MediaService<br/>Path-safe FileResponse + Range 206"]
        DataSvc["PersistenceService<br/>SQLModel CRUD + SessionState"]
    end

    subgraph Storage["Armazenamento Local (fora do Git)"]
        SQLite[("SQLite WAL<br/>data/warden_desk.db")]
        AudioDir[("Pasta de Áudio Configurável<br/>library.yaml + *.ogg/*.opus")]
    end

    Warden -->|"Cliques / Arrasto / Saída de Som"| UI
    UI -->|"Ações"| Store
    Store -->|"Eventos de estado"| UI
    Store -->|"Comandos de mix"| AudioEngine
    AudioEngine -->|"Eventos (crossfade, track, error)"| UI
    Store -->|"GET/PUT/POST JSON"| ApiClient
    ApiClient -->|"HTTP /api/*"| ApiLayer
    AudioEngine -->|"GET /api/media/{asset_id}<br/>(Range + fetch decode)"| ApiLayer

    ApiLayer --> CatalogSvc
    ApiLayer --> MediaSvc
    ApiLayer --> DataSvc

    CatalogSvc -->|"Lê & valida"| AudioDir
    MediaSvc -->|"Stream seguro"| AudioDir
    DataSvc -->|"Lê & grava"| SQLite
```

---

## 2. Diagrama do Grafo de Áudio (Web Audio API — ADR-003)

```mermaid
flowchart LR
    subgraph MusicChannel["Canal Música (Streaming A/B — Equal-Power Crossfade)"]
        DeckA["HTMLAudioElement A<br/>MediaElementSource"] --> GainA["GainDeckA<br/>(cos/sin curve)"]
        DeckB["HTMLAudioElement B<br/>MediaElementSource"] --> GainB["GainDeckB<br/>(cos/sin curve)"]
        GainA --> MusicBus["MusicBusGain"]
        GainB --> MusicBus
        MusicBus --> DuckGain["MusicDuckGain<br/>(-6 dB / 2s no Stinger)"]
    end

    subgraph AmbienceChannel["Canal Ambiente (AudioBuffer Loops Sem Emenda)"]
        AmbA["AmbienceDeck A<br/>(AudioBufferSource loop)"] --> AmbGainA["GainAmbA"]
        AmbB["AmbienceDeck B<br/>(AudioBufferSource loop)"] --> AmbGainB["GainAmbB"]
        AmbGainA --> IntensityGain["IntensityGain<br/>(Slider 0-100%)"]
        AmbGainB --> IntensityGain

        Elem["Elementos Contextuais (1..5)<br/>AudioBufferSource loop + fade 0.5s"] --> IntensityGain
        Layers["Camadas Livres (1..4)<br/>AudioBufferSource loop + vol próprio"] --> AmbienceBus["AmbienceBusGain"]
        IntensityGain --> AmbienceBus
    end

    subgraph SfxChannel["Canal SFX & Stinger (AudioBuffer Pré-carregado)"]
        SfxPool["Pool SFX (até 8 vozes)<br/>Voice stealing + onended cleanup"] --> SfxBus["SfxBusGain"]
        Stinger["Stinger One-Shot<br/>(dispara ducking na Música)"] --> SfxBus
    end

    DuckGain --> MasterGain["MasterGain"]
    AmbienceBus --> MasterGain
    SfxBus --> MasterGain

    MasterGain --> PauseGain["PauseGain<br/>(fade 0.5s)"]
    PauseGain --> PanicGain["PanicGain<br/>(<= 100ms mute / 1s resume)"]
    PanicGain --> Limiter["DynamicsCompressorNode<br/>(Safety Limiter anti-clipping)"]
    Limiter --> Out(("AudioContext.destination<br/>Caixas do Notebook"))
```

---

## 3. Respostas aos Riscos Levantados pelo PM

| Risco | Resposta Arquitetural | ADR / Referência |
|---|---|---|
| **Loops com emenda** (`HTMLMediaElement.loop` tem gap) | Sim: **todos os loops** (`ambience`, `variant`, `element`, `layer`) usam `AudioBufferSourceNode` com `loop = true` sobre arquivos **OGG Opus** (sem *encoder padding* do MP3). Apenas música longa usa `HTMLAudioElement` em streaming, pois música não faz loop seco — faz crossfade de 2–4 s entre faixas da playlist. | ADR-003, ADR-004 |
| **Memória com muitos buffers** | Orçamento rígido de **256 MB** de RAM para `AudioBuffer` decodificados (calculado por `length * channels * 4`). `sfx` e `stinger` (~20–30 MB) ficam fixos (*pinned*); `ambience`, `variant`, `element` e `layer` usam cache **LRU** que descarta os inativos mais antigos quando o teto é atingido. Nós descartados chamam `.disconnect()` no `onended`. | ADR-003, `spike-audio.md` |
| **Autoplay (inicial e pós-F5)** | `AudioContext` nasce `suspended`. Antes de clicar em **"Iniciar Sessão"** (ou **"Retomar Sessão"** após F5), `AudioEngine` expõe `audioLocked = true`, bloqueia comandos de reprodução e notifica a UI via `engine:lockChanged`. O estado visual (zona, ambiente, preset, volumes) já é restaurado do SQLite imediatamente no load; ao clicar no botão, o `AudioContext.resume()` é executado no gesto do usuário e o mix sobe com fade-in suave. | ADR-003, ADR-006 |
| **Evolução para Desktop (pywebview/Tauri) e LAN (celular)** | O backend é 100% agnóstico de UI (apenas REST JSON + mídia) e o estado desejado (`SessionState`) já vive no SQLite com controle de versão. Para **Desktop**, basta abrir `http://127.0.0.1:8420` dentro de uma webview com `WARDEN_AUTO_OPEN_BROWSER=false`. Para **LAN**, basta expor `0.0.0.0` e adicionar `WS /api/ws/session` transmitindo deltas do `SessionState` entre o celular (Controller) e o notebook (Audio Host). | ADR-001, ADR-006, ADR-008 |

---

## 4. Pontos de Sincronia com o Designer

1. **Dados expostos pela API e pelo `AudioEngine` para os estados E6:**
   - Áudio bloqueado → `AudioEngine.isLocked` + evento `engine:lockChanged`.
   - Carregando biblioteca/asset → `engine:loadingProgress` (`percent`, `loaded`, `total`).
   - Asset ausente/corrompido → `GET /api/library/validation` + campo `available: false` no catálogo + evento `engine:assetError`.
   - Zona sem faixas → `library.zones[i].track_count === 0`.
   - Crossfade em andamento → `engine:crossfadeProgress` (`channel`, `progress`, `active`).
   - Faixa atual → `engine:trackChanged` (`trackId`, `title`, `author`, `zoneId`).
   - Preset modificado → `sessionState.is_preset_modified` (calculado no `StateStore` comparando estado atual com snapshot do preset ativo).
   - Autosave das notas → estado local `idle | saving | saved | error` retornado por `PUT /api/notes/{id}`.
   - Disparo de SFX / Stinger → `AudioEngine.triggerSfx(assetId)` retorna síncrono + emite `engine:sfxTriggered` (`assetId`, `title`, `isStinger`, `duckApplied`) para flash de 220 ms no pad e rótulo `ÚLTIMO: <título>`.
2. **Estrutura de pastas, slugs e CSS (fechado com Designer):**
   - Slugs técnicos padronizados em **EN** em todo o contrato (`routine`, `mystery`, `hunt`, `panic`, `horror`, `tragedy`, `isolation`, `paranoia`, `silence`, `combat` e variantes `normal | emergency | no_power`), mantendo os rótulos visíveis (`name`) em PT-BR.
   - `web/css/tokens.css` receberá a versão final do Design System v0 (`docs/design/tokens.css`), sobrescrevendo `--accent-mood` e `--accent-mood-dim` via `body[data-mood="<zone_id>"]` e `body[data-combat="true"]`.
   - O protótipo hi-fi (`docs/design/prototype/cockpit.html`) migrará diretamente para `web/index.html` + `web/css/` na M1 usando atributos `data-action` e `data-slot` estáveis.
