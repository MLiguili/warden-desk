# Resumo Executivo — Discovery & POCs (Frentes A e B)

| Campo | Valor |
|---|---|
| **Projeto** | Warden Desk (*Mothership RPG* — cockpit local em FastAPI + Vanilla JS ESM) |
| **Documentos Consolidados** | [01-fontes-audio-scifi.md](01-fontes-audio-scifi.md) (Frente A) · [02-benchmark-github-sound-managers.md](02-benchmark-github-sound-managers.md) (Frente B) |
| **Alvos Arquiteturais Avaliados** | `PRD-v2`, `ADR-003`, `ADR-004`, `ADR-005`, `ADR-007` e `spike-audio.md` |

---

## 1. Veredito Objetivo das Duas POCs

### 1.1 Decisões Consolidados (O que Adotar, Ressalvar ou Descartar)

| Eixo | Decisão | Item / Solução | Justificativa Pragmática |
|---|---|---|---|
| **Motor de Áudio** | ✅ **ADOTAR** | **Web Audio API Pura** em Vanilla JS ESM (arquitetura híbrida: 2 decks `<audio>` → `MediaElementAudioSourceNode` + `AudioBufferSourceNode` com cache LRU 256 MB) | Único caminho que entrega simultaneamente streaming sem explodir a RAM (~144 MB vs. ~1,76 GB), loops *sample-accurate*, *equal-power crossfade* (`cos`/`sin`), *ducking* de stinger (−6 dB), `PanicGain` e `DynamicsCompressorNode` sem build/bundlers. |
| **Bibliotecas JS** | ❌ **DESCARTAR** | **Howler.js** e **Tone.js** (`standardized-audio-context` / `@nkzw/audio` também desnecessários) | **Howler.js** (`html5: true`) bypassa o `AudioContext` e quebra ducking/Panic/compressor em streaming, além de fazer fade linear. **Tone.js** (~50–70 KB gzip) é focado em DAW/síntese e conflita com zero-build ESM. |
| **Referência Externa** | ⚠️ **UX APENAS** | **SoundTale** e **Moodist / Kenku FM / Blanket / ttrpg-sfx** | SoundTale é código fechado (sem SDK/repo); copiar apenas o fluxo de UX. De **ttrpg-sfx** e **Kenku FM** vêm padrões técnicos diretos (pipeline FFmpeg Opus + *tail-to-head crossfade*, referência local sem cópia de arquivos). |
| **Entrega de Mídia** | ✅ **ADOTAR** | **Arquivos locais pré-processados em OGG Opus** (`48 kHz`), servidos via `GET /api/media/{asset_id}` (Range Requests) | Elimina dependência de internet na mesa presencial e remove o *encoder delay/padding* de MP3 que quebra loops contínuos. |
| **Streaming / Embeds** | ❌ **DESCARTAR** | **YouTube, Spotify Web Playback SDK, SoundCloud, Tabletop Audio Embed** | CORS e DRM/EME impedem roteamento no `AudioContext` (sem crossfade, sem Panic Mute, sem ducking); Spotify só permite 1 stream por conta; ToS vedam captura/ripping; anúncios quebram o terror na mesa. |
| **Fontes de Áudio (Base Livre)** | ✅ **ADOTAR (P1)** | **Freesound (`CC0`/`CC-BY`)**, **Sonniss GDC Bundles**, **NASA Audio Collection**, **Kenney.nl (`CC0`)**, **Incompetech (`CC BY 4.0`)**, **OpenGameArt (`CC0`/`CC-BY`)** | Permitem download em WAV/OGG, uso offline tranquilo e zero bloqueio caso o kit/app seja compartilhado no futuro (evitando apenas `GPL`/`CC-BY-SA` no OpenGameArt e `CC-BY-NC` quando possível). |
| **Fontes Pessoais / Restritas** | ⚠️ **RESSALVA** | **Tabletop Audio (`CC BY-NC-ND 4.0`)**, **BBC Sound Effects (`RemArc`)**, **Pixabay Audio**, **Mixkit**, **ZapSplat Free** | Funcionam **apenas para uso pessoal offline no `localhost` do Warden** (e no caso de Pixabay/MP3 ou Tabletop Audio exige corte de silêncio nas pontas). **Não podem** ser redistribuídas em um pacote público/comercial ou soundboard compartilhado. |
| **APIs de Curadoria** | ✅ **ADOTAR (CLI)** | **Freesound API v2** (+ **Openverse API** e **Internet Archive API** como apoio) | Excelente para um script CLI opcional em Python buscar por `CC0`/`CC-BY`, filtrar duração e puxar metadados prontos para o `library.yaml`. **Pixabay API descartada** (não suporta áudio, apenas imagens e vídeos). |

---

## 2. Impactos Recomendados para o Arquiteto

As duas POCs **validam o núcleo da arquitetura proposta** (`ADR-003`, `ADR-004`, `ADR-005`, `ADR-007` e `spike-audio.md`), mas revelaram **armadilhas concretas de runtime e licenciamento** que devem ser endereçadas antes/durante o código da M0/M1:

| Documento | O que Confirma | Ajustes / Complementos Recomendados |
|---|---|---|
| **[ADR-003](file:///c:/Marcel/rpg-os/docs/architecture/adr/003-motor-audio-navegador.md)** *(Motor de Áudio)* | - Modelo híbrido (`<audio>` streaming para música + `AudioBuffer` LRU 256 MB para loops + *pinned* para SFX).<br>- Crossfade *equal-power* (`cos`/`sin`, 64 pontos).<br>- `DynamicsCompressorNode` na saída e desconexão em `onended`. | 1. **Forçar `sampleRate: 48000` no `AudioContext`:** inicializar `new AudioContext({ sampleRate: 48000 })` (com fallback seguro) para evitar resampling implícito 48 → 44,1 kHz durante `decodeAudioData()`, que desalinha o *pre-skip* do OGG Opus e gera estalos nos loops.<br>2. **Proteger `setValueCurveAtTime` contra sobreposição (`NotSupportedError`):** trocas rápidas de zona/preset lançam exceção se outra curva ainda estiver ativa no mesmo `GainNode`. Adotar wrapper `scheduleSafeCurve()` usando `cancelAndHoldAtTime(now)` + re-escala da curva a partir de `gain.value`.<br>3. **Regra única de `createMediaElementSource()`:** instanciar os 2 elementos `<audio>` (Decks A e B) **uma única vez no boot** e reutilizá-los trocando apenas `.src` (com `crossOrigin = 'anonymous'` e limpeza de listeners). Chamar `createMediaElementSource()` uma segunda vez no mesmo `<audio>` lança `InvalidStateError`.<br>4. **Bloqueio de eviction no LRU e `onended` seguro:** nunca chamar `.disconnect()` logo após `.stop()` (sempre dentro de `onended`), e não evictar do cache LRU um `AudioBuffer` enquanto `activeVoices > 0`. |
| **[ADR-004](file:///c:/Marcel/rpg-os/docs/architecture/adr/004-servir-arquivos-audio.md)** *(Mídia & Formatos)* | - Rota `GET /api/media/{asset_id}` com `FileResponse` / Range Requests.<br>- Proibição de MP3 para loops e padronização em OGG Opus. | 1. **Encoding explícito de Opus:** padronizar no futuro `scripts/prepare_audio.py` conversão via `ffmpeg -c:a libopus -ar 48000` em container OGG padrão (`.ogg`/`.opus`) com opção de **crossfade *tail-to-head*** na preparação, mantendo **WAV como fallback cirúrgico** apenas se algum micro-loop (< 3 s) apresentar clique residual.<br>2. **Padrão de loudness alinhado (NF9 + benchmark `ttrpg-sfx`):** normalizar música/ambientes/camadas com FFmpeg *two-pass* `loudnorm` em **−16 LUFS** (conforme NF9 — ou considerar −18/−20 LUFS para camas se quiser ainda mais headroom com 21 vozes). |
| **[ADR-005](file:///c:/Marcel/rpg-os/docs/architecture/adr/005-catalogo-biblioteca.md)** *(Catálogo `library.yaml`)* | - `library.yaml` declarativo fora do Git + SQLite para favoritos/presets.<br>- Validação de arquivos ausentes/corrompidos sem crashar o app. | 1. **Conformidade estrita TASL (CC-BY 4.0 §3(a)2):** adicionar ao bloco `credit` os campos opcionais `license_url` (ou resolução automática via mapa de IDs SPDX: `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`, `Public-Domain-NASA`, `Sonniss-GDC`), `modified: bool` e `modification_note` (necessário porque normalizar para −16 LUFS e cortar loops configuram modificação na CC-BY 4.0).<br>2. **Ganho por faixa (`gain_db`):** adicionar campo opcional `gain_db: float = 0.0` no asset do `library.yaml` para ajuste fino sem precisar re-encodar o arquivo.<br>3. **Script auxiliar opcional de curadoria (Freesound API v2):** um script simples que consulta por `API Key` (ou OAuth2 para originais WAV) pode preencher rascunhos de entradas no `library.yaml` já com `author`, `source_url` e `license`. |
| **[ADR-007](file:///c:/Marcel/rpg-os/docs/architecture/adr/007-arquitetura-frontend.md)** *(Front-end)* | - Vanilla JS ES Modules nativos (`<script type="module">`) sem build e sem `node_modules`. | **100% confirmado** pelo benchmark (`Simple Soundboard` prova a viabilidade em TTRPG; Howler e Tone só trariam atrito e limitações sem build). |
| **[spike-audio.md](file:///c:/Marcel/rpg-os/docs/architecture/spike-audio.md)** *(Spike A5)* | - Matriz H1–H7 cobre os pontos certos e o orçamento de memória (< 256 MB) está matematicamente validado. | Incluir **3 checagens práticas explícitas** durante a execução auditiva do spike no Chrome/Edge:<br>- **H1:** acionar troca de zona **durante** um crossfade em andamento (validar ausência de `NotSupportedError` e saltos de volume) + validar reuso dos 2 `<audio>` após 10+ trocas de `.src`.<br>- **H2:** comparar auditivamente no Chromium 10 repetições de um mesmo loop em **OGG Opus (48 kHz)** vs. **OGG Vorbis** vs. **WAV**, validando ausência de clique no `pre-skip`.<br>- **H6:** testar o *soak test* verificando se há acúmulo de listeners nos elementos `<audio>` dos Decks A/B. |

---

## 3. Próximos Passos Práticos para o PM / Warden (Montagem do Kit Mínimo M0)

Plano enxuto para o Marcel montar os **55 ativos mínimos do PRD §6** (20 músicas + 3 ambientes c/ variantes + ~9 elementos + 3 camadas + 15 SFX + 2 stingers) em **1 fim de semana (~6 a 8 horas focadas)**:

### Passo 1 — Preparar a pasta local e ferramentas (~30 min)
1. Criar a pasta configurável fora do Git (ex.: `C:\Audio\warden-kit\` com subpastas `music/`, `ambience/`, `elements/`, `layers/`, `sfx/`, `raw/`).
2. Garantir o **FFmpeg** instalado no PATH do Windows (`winget install Gyan.FFmpeg`) para normalização e conversão para OGG Opus.
3. Criar uma conta gratuita no **Freesound** (`https://freesound.org`) — e, se desejar automatizar buscas, gerar uma API Key em `https://freesound.org/apiv2/apply/`.

### Passo 2 — Coletar o núcleo limpo (`CC0` / `CC-BY` / Domínio Público) (~3,5 a 4,5 h)
Seguir exatamente o mapa de termos de busca da [Seção 4 do documento 01-fontes-audio-scifi.md](01-fontes-audio-scifi.md#4-roteiro-prático-de-curadoria-para-o-kit-mínimo-da-m0-prd-6), na ordem de maior retorno por hora:
1. **Música (20 faixas — ~1,5 h):**
   - Puxar 10–12 faixas de tensão/horror/isolamento/rotina no **Incompetech** (`https://incompetech.com/music/royalty-free`, copiar o texto padrão `CC BY 4.0` no ato).
   - Completar as zonas de *Combate*, *Caçada* e *Pânico* no **OpenGameArt** (`https://opengameart.org`, filtrar **apenas `CC0` e `CC-BY`**) e **Freesound** (`CC0` drones para *Horror* e *Silêncio/Neutro*).
2. **Ambientes + Variantes + Elementos + Camadas (~1,5 h):**
   - Baixar **WAV/FLAC/OGG** (evitar MP3 como fonte!) no **Freesound** (`CC0`/`CC-BY`) para os 3 arquétipos: *Cargueiro Industrial*, *Estação/Laboratório* e *Superfície Hostil/Derelict*.
   - **Atalho de produtividade:** para as variantes *Emergência*, derivar localmente no FFmpeg misturando o loop *Normal* com um alarme filtrado (*low-pass* ~800 Hz).
   - Baixar as 3 camadas (*Estática de Rádio*, *Respiração EVA*, *Sonar*) usando **Freesound (`CC0`)** + **NASA Audio Collection** (`https://archive.org/details/nasaaudiocollection`) para comunicações de rádio reais.
3. **15 SFX + 2 Stingers (~1 h):**
   - Usar **Kenney.nl** (`CC0`) para bips/terminais/UI; **Freesound (`CC0`)** + **1 pacote Sonniss GDC** (ou **itch.io** `CC0`) para portas hidráulicas, monstros, impactos metálicos e os 2 stingers.
   - *(Opcional apenas para uso pessoal local na mesa)*: complementar algum ambiente ou stinger faltante com **Tabletop Audio** ou **Mixkit/Pixabay**, marcando claramente no `library.yaml` para nunca redistribuir esses itens.

### Passo 3 — Processar em lote e validar no Spike (~1,5 a 2 h)
1. Passar os áudios por FFmpeg **two-pass `loudnorm` (−16 LUFS, TP −1.5 dBTP)** convertendo para **OGG Opus (`libopus`, 48 kHz, 96–128 kbps)**.
2. Para ambientes/elementos/camadas que tenham emenda audível (ou origem MP3), aplicar `silenceremove` + `acrossfade` *tail-to-head* (receitas prontas na [Seção 5.2 do doc A](01-fontes-audio-scifi.md#52-comandos-ffmpeg-recomendados-windows-powershell--cli)).
3. Registrar cada arquivo no `WARDEN_AUDIO_DIR/library.yaml` no ato do download/conversão com `author`, `source_url`, `license`, `license_url` e `modified: true`.
4. Rodar alguns dos `.ogg` reais gerados no harness do `spikes/audio-spike/` no Chrome/Edge para validação auditiva final de H1 e H2 antes de iniciar a M1.
