# Benchmark GitHub — SoundTale e Sound Managers Open-Source para o Warden Desk

> **Frente B (Discovery / POC Benchmark)** — Pesquisa aplicada à arquitetura de áudio e catálogo do **Warden Desk** (FastAPI + HTML/CSS/Vanilla JS ES Modules sem etapa de build [ADR-007], Chrome/Edge desktop ≥ 1366×768, sessões contínuas de 4 h).

---

## 1. Análise do SoundTale (Referência Comercial)

### 1.1 Natureza do Projeto e Arquitetura Pública
O **SoundTale** é um aplicativo comercial e **proprietário (código fechado)** desenvolvido por Darius Sobolewski / Late Entertainment Group, distribuído por lojas de aplicativos (Windows/PC, Android e iOS) e monetizado via compra/assinatura.

- **Código-fonte / SDK:** Não existe repositório público no GitHub, SDK aberto nem API pública documentada.
- **Stack interna (Unity / C#):** Embora ferramentas comerciais multiplataforma desse perfil costumem usar engines como Unity/C#, a documentação pública do SoundTale não expõe detalhes oficiais de sua stack ou pipeline interno de áudio. Portanto, **não há código, formato de manifest ou arquitetura interna reaproveitável**.

### 1.2 O que aproveitar vs. o que descartar para o Warden Desk

| Dimensão | Aproveitar como Referência (UX / Produto) | Não se Aplica à Arquitetura Web do Warden Desk |
| :--- | :--- | :--- |
| **Cenas e Ambientes** | Conceito de cenas prontas com modificadores contextuais rápidos (ex.: intensidade de multidão, variação dia/noite) e composição livre de camadas. | Conteúdo fechado/empacotado em binário nativo sem catálogo local declarativo aberto (`library.yaml`). |
| **Transição Musical** | Troca fluida entre *moods* musicais (calmo, tenso, terror, combate) sem cortes abruptos durante a narrativa. | Mixers/engines nativos de desktop/mobile com acesso direto ao sistema de áudio do SO fora das restrições do navegador. |
| **Soundboard & Eventos** | Gatilhos imediatos (one-shots) separados da trilha e do ambiente contínuo para resposta instantânea na mesa. | Sincronização remota P2P/sala proprietária (*Sound Receiver*) para jogadores online — fora do escopo local do cockpit. |
| **Execução** | Fluxo ágil focado no mestre em mesa (poucos cliques entre estado de cena e disparo de evento). | Distribuição multiplataforma mobile/desktop nativa; o Warden Desk é **100% browser local** (Chrome/Edge desktop). |

---

## 2. Benchmark de Projetos Open-Source no GitHub

Foram pesquisados e verificados **8 projetos open-source relevantes** no GitHub (os 3 obrigatórios + 5 projetos focados em TTRPG/mixers web e locais), além de bibliotecas Web Audio analisadas na Seção 4.

### 2.1 Tabela Comparativa Consolidada

| Projeto & Repositório | Licença | Stack Principal | Motor / Pipeline de Áudio | O que Faz Bem (Lições) | Por que Não Serve Integralmente / Limitações |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Kenku FM**<br>https://github.com/owlbear-rodeo/kenku-fm | GPL-3.0 | Electron (Castlabs w/ Widevine), TypeScript, React, Redux Toolkit, Fastify | **Howler.js (`^2.2.4`)** + captura de `BrowserView` via `AudioWorklet` + grafo `AudioContext` → Discord (`@discordjs/voice`) | Referencia arquivos locais pelo caminho sem duplicar mídia; separa playlists e soundboard; servidor Fastify local para controle remoto (Stream Deck). | Arquitetura pesada (Electron + Webpack + React + Discord bot); licença **GPL-3.0** (copyleft forte); usa Howler com limitações para grafo multi-bus nativo. |
| **Moodist**<br>https://github.com/remvze/moodist | MIT | React, TypeScript, PWA (Docker self-host) | **Howler.js (`^2.2.4`)** + Web Audio API (inclui geradores binaurais/isocrônicos) | UX limpa para mixagem simultânea de camadas; fades suaves no play/stop/sleep timer; presets salvos e serialização em URL (e backend SQLite em extensões self-hosted). | Voltado a foco/produtividade (sem decks A/B de música, sem ducking/stingers, sem one-shots de TTRPG); depende de React/build e Howler.js. |
| **Blanket**<br>https://github.com/rafaelmardojai/blanket | GPL-3.0 | Python 3, PyGObject, GTK4, libadwaita, Meson/Ninja | **GStreamer 1.0** nativo (sem browser) | Excelente organização de presets e volumes individuais por camada; documentação rigorosa de atribuição/licenças (`SOUNDS_LICENSING.md`); suporte a importação de `.ogg`. | App desktop Linux/GNOME (GStreamer + GSettings + `.gresource`); não roda no navegador e é **GPL-3.0**. |
| **ttrpg-sfx**<br>https://github.com/biozal/ttrpg-sfx | MIT | Python / Shell pipeline + Soundboard Web | **Web Audio API** pura no navegador (evita `<audio loop>`) + pipeline FFmpeg/Opus | Evita explicitamente `<audio loop>` por micro-gaps; faz crossfade *tail-to-head* na preparação do asset; normaliza beds em **−20 LUFS** e SFX em pico; entrega em **Opus 96 kbps**. | Focado em geração local de áudio por IA (Apple MLX); soundboard é apenas interface auxiliar sem decks de streaming nem catálogo YAML/SQLite. |
| **Ascapes Mixer**<br>https://github.com/ilyaly/ascapes-mixer | MIT | Desktop app (ecossistema Electron / JS / React) + IndexedDB | Reprodução web/Electron em 3 canais dedicados (música, ambiência, SFX) | Separação explícita nos **3 barramentos semânticos** (música, ambiência, SFX), exatamente alinhada ao ADR-003; playlists com alias e drag-and-drop. | Copia áudio para `%localappdata%` e guarda metadados em IndexedDB (frágil para bibliotecas grandes/portáveis); acoplado a Electron. |
| **RPG-Ambience**<br>https://github.com/JakobKallin/RPG-Ambience | GPL-3.0 | JavaScript client-side estático + integração Google Drive | Áudio web em navegador organizado por Cenas e Camadas | Modelo claro de **Cenas → Camadas** combinadas dinamicamente com suporte visual por cena; roda 100% no browser. | Repositório **arquivado** (sem manutenção); acoplado ao Google Drive como backend de mídia; licença **GPL-3.0**. |
| **Simple Soundboard**<br>https://github.com/vietthe.dev/simple-soundboard | MIT | HTML + Vanilla JS estático (sem etapa de build) | HTML5 / Web Audio API com controles de loop, *scrub*, `fade in` e `fade out` | Prova que zero-build funciona bem em TTRPG; arquivo declarativo (`definitions.js`) e separação de contextos (`soundboard.html?combat`). | Sem barramento unificado com compressor/ducking, sem streaming A/B *equal-power* nem cache LRU para sessões longas. |
| **Tabletop RPG Sound Mixer**<br>https://github.com/sheldarr/tabletop-rpg-sound-mixer | MIT | JavaScript / Web | Reprodução web de camadas e efeitos para TTRPG | Simplicidade direta de mixer web voltado a mesas de RPG. | Projeto legado (2017) sem gestão avançada de memória, crossfade equal-power ou catálogo declarativo robusto. |

> **Nota adicional de pesquisa:** Também foi inspecionado o **TableTopManager** (`https://github.com/nmpeckham/tabletopAudio`), construído em **Unity / C#** para desktop, porém **sem arquivo de licença open-source explícita** no repositório — portanto inadequado como base de código ou referência de motor web.

### 2.2 Síntese das Lições Aproveitáveis por Projeto

1. **Kenku FM:** Confirmou que referenciar arquivos locais por caminho (em vez de copiá-los/importá-los para um diretório interno) evita duplicação de gigabytes de áudio — padrão já contemplado pelo `library.yaml` (ADR-005). A existência de um servidor HTTP local (Fastify no Kenku; FastAPI no Warden Desk) também valida nossa escolha arquitetural.
2. **Moodist:** Referência direta de ergonomia para **camadas de ambiente simultâneas** com sliders individuais, fade suave no play/stop e serialização compacta de presets (estado = mapa `{ track_id: volume, ... }`).
3. **Blanket:** Traz duas práticas importantes para o Warden Desk: (a) controle de atribuição/licença por faixa (`SOUNDS_LICENSING.md`), útil caso o catálogo local misture faixas próprias e CC0/CC-BY; (b) separação clara entre *presets* salvos pelo usuário e os ativos de áudio base.
4. **ttrpg-sfx:** É o achado técnico mais alinhado ao nosso motor Web Audio. Ele documenta na prática que:
   - `<audio loop>` produz micro-gaps audíveis no navegador;
   - loops perfeitos exigem preparação de áudio (*tail-to-head crossfade*) + decodificação via Web Audio (`AudioBufferSourceNode`);
   - **padronização de loudness** entre camadas (**−20 LUFS** para camas contínuas vs. normalização de pico para SFX) evita sustos de volume e reduz a carga do `DynamicsCompressorNode` na saída.
5. **Ascapes Mixer & Simple Soundboard:** Validam a divisão em 3 domínios (Música / Ambiência / SFX) e confirmam que Vanilla JS estático sem bundler atende com folga controles de mesa em tempo real.

---

## 3. Respostas Técnicas Específicas para o Motor do Warden Desk

### 3.1 Loop Sem Emenda (*Gapless*) no Navegador

#### Comparativo de Formatos no `decodeAudioData()` (Chromium / Chrome / Edge)

| Formato | Comportamento do Encoder / Padding | `decodeAudioData()` no Chromium | Adequação no Warden Desk |
| :--- | :--- | :--- | :--- |
| **MP3** | Frames fixos de **1152 samples** (MPEG-1 Layer III) ou **576 samples** (MPEG-2). Encoder LAME injeta **576 samples** de *encoder delay* + ~528–529 samples de *decoder delay* (~1105–1152 samples totais) e *padding* de silêncio no final do último frame. | Mesmo com headers Xing/LAME, o suporte ao *gapless trimming* dentro de `decodeAudioData()` é inconsistente entre decoders e deixa micro-gaps/cliques na emenda do loop. | **Evitar para loops.** Aceitável apenas em `<audio>` para música longa não-loopável (ou com fade). |
| **OGG Vorbis** (`.ogg`) | Usa *granule position* no container Ogg para descartar padding inicial e final. | Historicamente mais previsível no `decodeAudioData()` do Chromium e Firefox, porém menor eficiência de compressão que Opus e sujeito a pequenos artefatos se o arquivo não tiver zero-crossing na emenda. | **Boa alternativa**, especialmente para ambientes curtos já editados para loop. |
| **OGG Opus** (`.opus` / `.ogg`) | Exige **pre-skip** no header de identificação (tipicamente **312–384 samples** a 48 kHz = 6,5–8 ms) e *end-trimming* via *granule position*. Blocos de frame de 2,5 ms a 20 ms. | Suportado no Chromium moderno, mas **sensível a 3 armadilhas reais** (detalhadas abaixo) quando usado em `AudioBufferSourceNode.loop = true`. | **Padrão recomendado (ADR-004)**, *desde que* aplicadas as mitigações de sample rate e container. |
| **WAV (PCM 16/24-bit)** | Sem frames comprimidos, sem *pre-skip*, sem *padding* de encoder. | Decodificação determinística e precisa ao sample (*sample-accurate*) em `loopStart` / `loopEnd`. Alto consumo de disco/rede local. | **Fallback cirúrgico** para micro-loops críticos ou SFX/stingers muito curtos se algum `.opus` apresentar estalo. |

#### `AudioBufferSourceNode (loop = true)` vs. `HTMLMediaElement (<audio loop>)`
- **`<audio loop>`:** O navegador gerencia o streaming no pipeline de mídia nativo, mas **sempre** introduz um *gap* perceptível (de dezenas a centenas de milissegundos) ao reiniciar o arquivo no Chromium, tornando-o **inadequado** para camas ambientes contínuas e variantes de cena (confirmado também pela experiência do `ttrpg-sfx`). Serve apenas para música longa com crossfade entre os Decks A/B.
- **`AudioBufferSourceNode` (`loop = true`):** Opera diretamente sobre PCM 32-bit float em RAM (`AudioBuffer`), permitindo loop **sample-accurate** e controle exato de `loopStart` e `loopEnd`.

#### Armadilhas Críticas do `decodeAudioData()` com OGG Opus no Chromium e Mitigações
1. **Resampling implícito destrói o alinhamento do *pre-skip*:** Opus opera nativamente a **48 kHz**. Se o `AudioContext` for criado sem especificar `sampleRate` e o dispositivo do usuário rodar a **44,1 kHz**, `decodeAudioData()` fará resampling automático de 48 kHz → 44,1 kHz, podendo borrifar/desalinhar as bordas exatas de *pre-skip* e fim do buffer.
   - **Mitigação:** Inicializar o contexto explicitamente com `new AudioContext({ sampleRate: 48000 })` (com fallback seguro caso o hardware/driver rejeite).
2. **Headers Ogg Opus malformados ou truncados:** O Chromium exige pacotes de cabeçalho Ogg Opus válidos (`OpusHead` com *pre-skip* correto + `OpusTags`) e *granule position* final exata. Arquivos convertidos sem cuidado podem reter 6,5–8 ms de silêncio no início do `AudioBuffer` ou falhar na Promise de `decodeAudioData()`.
   - **Mitigação:** Padronizar codificação via `opusenc` ou `ffmpeg -c:a libopus` em container `.ogg`/`.opus` padrão; nunca usar frames Opus crus sem container Ogg.
3. **Descontinuidade de fase na emenda (clique sem gap):** Mesmo com *pre-skip* removido corretamente, um loop comprimido pode não terminar exatamente em *zero-crossing* devido à quantização por blocos (2,5–20 ms).
   - **Mitigação recomendada (ADR-004 + `ttrpg-sfx`):** Preparar os loops de ambiente com **crossfade interno *tail-to-head*** (ex.: últimos 50–200 ms misturados nos primeiros ms antes do corte final) na etapa de curadoria dos áudios, ou usar **WAV** exclusivamente para loops curtíssimos (< 3 s) onde qualquer milissegundo importe.

---

### 3.2 Crossfade Entre Faixas e Ambientes Sem Estalos ou Queda de Volume

#### Linear vs. Equal-Power (`cos`/`sin`)
- **Fade Linear:** Soma simples de amplitudes ($g_A = 1 - t$, $g_B = t$). No ponto médio ($t = 0{,}5$), ambos os canais ficam em $0{,}5$ (-6 dB cada). Como a potência acústica de sinais não-correlacionados soma em quadratura ($P \propto g_A^2 + g_B^2 = 0{,}25 + 0{,}25 = 0{,}5$), ocorre uma **queda audível de −3 dB** no meio da transição ("vale" de volume).
- **Equal-Power (`cos`/`sin`):** Mantém $g_A^2 + g_B^2 = 1$ ao longo de toda a curva:
  - Fade-out: $g_A(t) = \cos\left(t \cdot \frac{\pi}{2}\right)$
  - Fade-in: $g_B(t) = \sin\left(t \cdot \frac{\pi}{2}\right)$
  - Em $t = 0{,}5$, ambos valem $\frac{\sqrt{2}}{2} \approx 0{,}7071$ (−3 dB individuais, potência combinada constante em 0 dB). Isso valida plenamente a adoção de curva de **64 pontos** no `spike-audio.md`.

#### Armadilhas Reais da API `AudioParam` no Chromium

1. **`exponentialRampToValueAtTime()` falha com `0`:**
   - Lança **`RangeError`** se o valor alvo for `0` ou negativo, ou se o evento anterior na linha do tempo for `0` (matematicamente a curva exponencial nunca atinge ou cruza zero). Se usada para fade, exige piso como `0.0001` seguido de `setValueAtTime(0, endTime)`. Para crossfade A/B, **`setValueCurveAtTime` com `cos`/`sin` é superior**.
2. **`setValueCurveAtTime()` lança exceções estritas:**
   - **`InvalidStateError`:** se o `Float32Array` tiver menos de 2 elementos.
   - **`TypeError`:** se houver `NaN`, `Infinity` ou `-Infinity` no array.
   - **`RangeError`:** se `startTime < 0` ou `duration <= 0` (ou não-finito).
   - **`NotSupportedError` (armadilha mais frequente em UI interativa!):** se o intervalo $[T, T + D)$ de `setValueCurveAtTime(curve, T, D)` **sobrepuser qualquer outro evento ou curva já agendada** no mesmo `AudioParam` (ex.: o Warden aciona uma nova cena antes de terminar o crossfade de 2,5 s da cena anterior!).
3. **Saltos abruptos ao interromper automação:**
   - Chamar apenas `cancelScheduledValues(now)` apaga os eventos futuros e faz o ganho **pular de volta** para o último valor estático comprometido antes da curva, causando um estalo audível.

#### Padrão Seguro Obrigatório para Crossfade/Fade Interrompível (Chromium/Edge)

```javascript
/**
 * Agenda uma curva equal-power de forma segura mesmo se outra transição estiver ativa.
 * @param {AudioParam} gainParam - Parâmetro gain do GainNode alvo.
 * @param {number} now - audioCtx.currentTime atual.
 * @param {Float32Array} curve - Curva pré-computada (ex.: 64 pontos cos/sin).
 * @param {number} duration - Duração em segundos (> 0).
 */
export function scheduleSafeCurve(gainParam, now, curve, duration) {
  // 1. Congela o valor interpolado exato em `now` e descarta automações futuras,
  // evitando NotSupportedError por sobreposição de setValueCurveAtTime.
  if (typeof gainParam.cancelAndHoldAtTime === 'function') {
    gainParam.cancelAndHoldAtTime(now);
  } else {
    const current = gainParam.value;
    gainParam.cancelScheduledValues(now);
    gainParam.setValueAtTime(current, now);
  }

  // 2. Ancora explicitamente o início da nova transição se quiser adaptar a curva
  // a partir do valor congelado (gainParam.value) até o destino final.
  const startVal = gainParam.value;
  const endVal = curve[curve.length - 1];
  const adaptedCurve = new Float32Array(curve.length);
  const firstVal = curve[0];
  const span = endVal - firstVal;

  for (let i = 0; i < curve.length; i++) {
    // Re-escala a curva mantendo a forma trigonométrica a partir do ganho atual
    const progress = span !== 0 ? (curve[i] - firstVal) / span : i / (curve.length - 1);
    adaptedCurve[i] = startVal + (endVal - startVal) * progress;
  }

  gainParam.setValueCurveAtTime(adaptedCurve, now, duration);
}
```
> **Nota:** Re-escalar a curva a partir de `gainParam.value` garante zero estalos até quando o usuário interrompe um fade-in no meio (ex.: em `0.42`) e manda fazer fade-out imediatamente. Sem isso, a curva começaria em `1.0`, gerando um salto instantâneo `0.42 → 1.0`.

---

### 3.3 Gestão de Memória em Sessões Longas (4 horas) com Dezenas de Faixas

#### Custo Real de Memória: PCM Float32 (`AudioBuffer`) vs. Streaming (`<audio>`)
Um `AudioBuffer` armazena áudio descomprimido em **IEEE 754 float32 (4 bytes/sample por canal)** na memória do processo do renderer:

$$\text{Memória (bytes)} = \text{Sample Rate} \times \text{Duração (s)} \times \text{Canais} \times 4$$

- **Exemplo prático (1 música estéreo de 4 min a 48 kHz):** $48\,000 \times 240 \times 2 \times 4 \approx \mathbf{92{,}16\text{ MB}}$ em RAM (contra ~3–5 MB do `.ogg` comprimido!).
- Apenas 6 músicas decodificadas em `AudioBuffer` consumiriam **> 550 MB**, ultrapassando facilmente o teto de 256 MB e pressionando o heap em sessões de 4 horas.
- **Conclusão arquitetural:** A arquitetura híbrida do ADR-003 está correta:
  1. **Músicas longas:** streaming via `<audio>` + `MediaElementAudioSourceNode` (uso mínimo de RAM, leitura por *HTTP Range requests* no FastAPI — ADR-004).
  2. **Ambientes/variantes/elementos (10–60 s):** `AudioBuffer` com **cache LRU (teto de 256 MB)** contabilizado exatamente via `buffer.length * buffer.numberOfChannels * 4` bytes.
  3. **SFX one-shot e Stingers curtos (< 5 s):** *pinned* na memória para latência **< 50 ms**.

#### Armadilha Crítica: Regra Única de `createMediaElementSource()`
Pela especificação W3C Web Audio API e implementação do Chromium, **`audioCtx.createMediaElementSource(el)` só pode ser chamado UMA ÚNICA VEZ por instância de `HTMLAudioElement`**.
- Chamar uma segunda vez lança:
  `InvalidStateError: Failed to execute 'createMediaElementSource' on 'AudioContext': HTMLMediaElement already connected previously to a different MediaElementSourceNode.`
- Isso ocorre **mesmo** após pausar, trocar `src`, chamar `.disconnect()` ou até fechar/recriar o `AudioContext`.

**Implicação obrigatória para os Decks A e B do Warden Desk:**
- Instanciar **exatamente 2 elementos `<audio>` fixos** no boot do motor (`deckA.el`, `deckB.el`), chamar `createMediaElementSource()` **uma única vez** para cada deck e conectá-los permanentemente a `deckAGain` / `deckBGain` → `MusicBus`.
- Para trocar de faixa, **nunca** recrie o elemento nem chame `createMediaElementSource` novamente:
  1. Remova listeners pendentes (`onended`, `oncanplay`, `onerror`) ou use `AbortController` / referência fixa limpa;
  2. Pause e defina `el.crossOrigin = 'anonymous'` (antes de `src`, boa prática mesmo em `localhost`);
  3. Troque `el.src = novaUrl` e chame `el.load()` / `el.play()`.
  4. Ao limpar um deck ocioso após o fade-out, pause e opcionalmente libere o buffer de mídia interno com `el.removeAttribute('src'); el.load();` sem destruir o elemento nem seu `MediaElementAudioSourceNode`.

#### Limpeza de Nós Efêmeros (`onended`), Vazamentos e *Voice Stealing*
1. **Race condition de `stop()` + `disconnect()`:** Cada `AudioBufferSourceNode` é descartável (*one-shot* ou loop até ser parado). **Nunca** chame `source.disconnect()` imediatamente na linha seguinte a `source.stop()` — em versões do Chromium isso pode interromper o quantum de renderização antes da limpeza interna e reter referências no grafo. Sempre desconecte dentro de `source.onended = () => { source.disconnect(); gainNode.disconnect(); }` (e remova referências do mapa de vozes ativas).
2. **Despejo no LRU (256 MB):** Ao evictar um `AudioBuffer` do cache LRU, certifique-se de não manter referências em arrays globais de playlist ou closures de eventos para que o V8/Blink libere o array float32. Não evicte buffers que estejam com `AudioBufferSourceNode` atualmente tocando (mantenha contagem de uso ou só mova para elegível a despejo quando `activeVoices === 0`).
3. ***Voice Stealing* em SFX:** Para evitar saturação de CPU/compressor caso o usuário dispare cliques rápidos num mesmo botão SFX, defina um teto de vozes simultâneas (ex.: 16–24 vozes SFX totais, ou máx. 2–3 instâncias simultâneas por `trackId`), aplicando um micro-fade out (15–30 ms) na voz mais antiga antes de substituí-la.

---

### 3.4 Estruturação de Catálogo/Manifest, Tags, Camadas e Presets

#### Como os Projetos Analisados Estruturam Dados e Estado

| Projeto | Catálogo / Metadados de Faixas | Presets / Mixes / Estado do Usuário | Comparação com ADR-005 (`library.yaml` + SQLite) |
| :--- | :--- | :--- | :--- |
| **Moodist** | Definições estáticas no código-fonte (`src/` — ID, título, ícone, categoria, arquivo). | Salva mixes localmente (e via URL query string); extensões self-hosted adicionam SQLite. | Estático no código exige recompilação/deploy; `library.yaml` desacoplado permite editar a pasta de áudio sem mexer no app. |
| **Blanket** | Arquivos em `.gresource` / pasta de dados + tabela separada de licenças (`SOUNDS_LICENSING.md`). | GSettings (chave-valor nativa GNOME) com volumes por som e presets. | **Lição útil:** incluir campo opcional `license`/`attribution` no catálogo; GSettings não se aplica à web, onde SQLite é superior. |
| **Kenku FM** | Indexa arquivos locais por **caminho absoluto/relativo** sem copiar arquivos. | `electron-store` (JSON local) + `redux-persist` para playlists e soundboard. | **Valida o ADR-005:** referenciar arquivos locais evita duplicação. Porém, YAML editável por humano é muito melhor para curadoria offline que JSON gerado por Redux. |
| **Ascapes Mixer** | Copia arquivos para pasta interna + registra metadados no **IndexedDB**. | Playlists e aliases no IndexedDB do navegador. | IndexedDB acopla biblioteca ao perfil/origem do navegador (perde-se ao limpar dados do browser); SQLite no servidor FastAPI é durável e portável. |
| **Simple Soundboard** | Arquivo `definitions.js` declarativo por contexto (`?combat`). | Sem persistência de presets; configuração puramente no arquivo. | Abordagem declarativa é ótima e reforça a simplicidade do `library.yaml`. |

#### Recomendações Diretas para o `library.yaml` + SQLite (ADR-005)
- **Confirmar a separação:** Catálogo imutável/curado pelo Warden em `library.yaml` (caminhos relativos à pasta de áudio, categorias `music`/`ambience`/`sfx`/`stinger`, `tags`, `loop`, `gain_db` ou `lufs_offset`) + estado dinâmico e personalizável em **SQLite** (favoritos, presets de cena com mapa `{ track_id: { active, volume } }`, histórico/volumes).
- **Adicionar suporte opcional de ganho por faixa (`gain_db`):** Como bibliotecas de TTRPG vêm de fontes heterogêneas, um campo declarativo de ganho no `library.yaml` (ou pré-normalização estilo `ttrpg-sfx` a −20 LUFS para ambientes) evita que o Mestre precise reajustar sliders a cada troca de cena.
- **Resiliência a arquivos movidos:** Como ensina o Kenku FM ao referenciar caminhos locais, o FastAPI deve validar a existência dos arquivos no scan do `library.yaml` e sinalizar faixas quebradas na UI sem derrubar o carregamento da cena inteira.

---

## 4. Comparativo de Bibliotecas Web Audio vs. Web Audio API Pura

### 4.1 Tabela Comparativa

| Critério | Web Audio API Pura (ESM nativo) | Howler.js (`goldfire/howler.js`) | Tone.js (`Tonejs/Tone.js`) | `standardized-audio-context` (`chrisguttandin/...`) | `@nkzw/audio` (`nkzw-tech/audio`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Repositório / Licença** | Padrão W3C nativo do browser (zero deps) | https://github.com/goldfire/howler.js (MIT) | https://github.com/Tonejs/Tone.js (MIT) | https://github.com/chrisguttandin/standardized-audio-context (MIT) | https://github.com/nkzw-tech/audio (MIT) |
| **Tamanho de Bundle (gzip)** | **0 KB** | ~10 KB gzip (global UMD/CJS, precisa shim/CDN para ESM puro) | **~50–70 KB gzip** (~200–300+ KB minificado) | ~20–25 KB gzip (~80–100 KB min) | ~10–15 KB gzip (ESM moderno) |
| **Aderência ao ADR-007 (Vanilla JS ESM sem build)** | **Total (100% nativo)** | Média (exige wrapper CDN/esm.sh ou cópia vendorizada; API global legada) | Baixa/Média (orientado a tree-shaking em bundlers; importmap via CDN pesado) | Alta (possui build ESM `es2019/module.js`), mas desnecessário se alvo é só Chrome/Edge | Média-Alta (ESM nativo, porém recursos avançados de streaming usam worker pensado para bundler) |
| **Grafo Multi-Bus (`MusicDuckGain`, `PanicGain`, `DynamicsCompressorNode`)** | **Total e explícito** | **Muito limitado** (depende de propriedades internas privadas `_node`, `_sounds` e quebra com `html5: true`) | Completo, mas encapsulado em abstrações próprias de DAW | Total (espelha a spec W3C nativa) | Bom para jogos (mixers + cache), porém menos direto para um grafo de ducking/compressor customizado |
| **Streaming de Músicas (`<audio>` + `MediaElementAudioSourceNode`)** | **Total** — passa normalmente pelo `MusicBus`, `MusicDuckGain`, `PanicGain` e `DynamicsCompressorNode` | **Quebrado no modo streaming:** `html5: true` **bypassa** o `AudioContext` e `Howler.masterGain` | Suporte secundário; foco em buffers/síntese | Total (nativo via `createMediaElementSource`) | Focado em `AudioBuffer` com decodificação parcial (`previewSeconds`) / worker AAC |
| **Crossfade Equal-Power (`cos`/`sin`)** | Nativo via `setValueCurveAtTime` (64 pontos) | `.fade()` nativo é **linear** (gera queda de −3 dB no centro); equal-power exige loop manual | Possui `CrossFade`, mas traz dezenas de KB de DSP não utilizado | Nativo via `setValueCurveAtTime` | Focado em fades simples de jogos |

### 4.2 Obstáculos Específicos Analisados

1. **Por que descartar Howler.js (`goldfire/howler.js`):**
   - **Quebra do grafo mestre ao fazer streaming (`html5: true`):** Para evitar decodificar músicas longas em RAM (90+ MB por faixa), o Howler exige `html5: true`. Porém, conforme documentado em issues do próprio repositório, `html5: true` **ignora completamente o Web Audio API graph** (`Howler.masterGain`, `AudioContext`), manipulando `.volume` via timers JS. Isso **inviabiliza** aplicar `MusicDuckGain` (−6 dB no Stinger), `PanicGain` e `DynamicsCompressorNode` sobre as músicas em streaming.
   - **Fade linear e acesso a nós privados:** O método `.fade()` nativo produz queda de volume no centro do crossfade; tentar inserir nós no grafo exige acessar propriedades internas não-documentadas (`sound._sounds[0]._node`), criando acoplamento frágil.
2. **Por que descartar Tone.js (`Tonejs/Tone.js`):**
   - **Peso e escopo excessivo:** São ~200–300+ KB minificados (~50–70 KB gzip) projetados para síntese sonora, instrumentos, sequenciadores e transporte musical (BPM/compasso) — funcionalidades que o Warden Desk não utiliza.
   - **Atrito com ADR-007:** O Tone.js assume uso de bundler (Vite/Webpack) para *tree-shaking* de seus módulos ESM; carregá-lo em Vanilla JS ESM sem build traz complexidade de import maps/vendorização sem benefício real sobre a Web Audio API nativa.
3. **Sobre `standardized-audio-context` e `@nkzw/audio`:**
   - `standardized-audio-context` resolve incompatibilidades históricas entre Safari/Firefox/Chrome, o que é redundante quando o requisito do Warden Desk restringe o alvo a **Chrome/Edge desktop recentes**.
   - `@nkzw/audio` é uma inspiração elegante para cache/decodificação moderna em jogos, mas não substitui nossa necessidade específica de dois decks `<audio>` ligados a `MediaElementAudioSourceNode` sob um barramento único de ducking e compressor.

### 4.3 Veredito Técnico Final

**Manter Web Audio API pura em Vanilla JS ES Modules (alinhado ao ADR-003 e ADR-007).**

O motor de áudio necessário ao Warden Desk tem escopo pequeno, determinístico e altamente específico (~300–500 linhas de JS modular bem estruturado: grafo de barramentos, 2 decks `<audio>` reutilizáveis, pool de `AudioBufferSourceNode` com cache LRU de 256 MB, `scheduleSafeCurve` com `cos`/`sin` e *ducking*). Nenhuma biblioteca de terceiros resolve simultaneamente streaming + ducking + compressor mestre + LRU + zero-build melhor que a API nativa do Chromium.

---

## 5. Resumo de Riscos Críticos para o Arquiteto

1. **Sample Rate mismatch no Opus (`decodeAudioData`):** Criar `new AudioContext({ sampleRate: 48000 })` para evitar resampling 48 kHz → 44,1 kHz que desalinha o *pre-skip* do OGG Opus e introduz estalos nos loops.
2. **Instanciação única de `MediaElementAudioSourceNode`:** Garantir por contrato do módulo de áudio que os 2 elementos `<audio>` (Deck A / Deck B) sejam criados uma única vez e jamais substituídos; trocar apenas `.src`.
3. **Concorrência de automação em `setValueCurveAtTime`:** Sempre usar `cancelAndHoldAtTime(now)` + adaptação a partir de `gain.value` antes de agendar nova curva; caso contrário, trocas rápidas de cena pelo Mestre lançarão `NotSupportedError` no console e travarão o crossfade.
4. **Vazamento de nós em sessões de 4 h:** Desconectar `AudioBufferSourceNode` e seus `GainNode` por voz exclusivamente dentro de `onended` (nunca sincronamente após `stop()`), e impedir despejo no cache LRU enquanto `activeVoices > 0`.
5. **Padronização de loudness e emendas dos loops:** Prever campo `gain_db` no `library.yaml` (ADR-005) e documentar no guia de curadoria de áudio o uso de `libopus` em container Ogg com crossfade *tail-to-head* (e WAV como fallback para micro-loops críticos).

---

## 6. URLs Verificadas nesta Pesquisa

- SoundTale (site oficial / listagens comerciais consultadas via busca): aplicativo proprietário fechado (sem repositório GitHub aberto).
- Kenku FM: https://github.com/owlbear-rodeo/kenku-fm (e `package.json`: https://github.com/owlbear-rodeo/kenku-fm/blob/main/package.json)
- Moodist: https://github.com/remvze/moodist
- Blanket: https://github.com/rafaelmardojai/blanket
- ttrpg-sfx: https://github.com/biozal/ttrpg-sfx
- Ascapes Mixer: https://github.com/ilyaly/ascapes-mixer
- RPG-Ambience: https://github.com/JakobKallin/RPG-Ambience
- Simple Soundboard: https://github.com/vietthe.dev/simple-soundboard
- Tabletop RPG Sound Mixer: https://github.com/sheldarr/tabletop-rpg-sound-mixer
- TableTopManager (Unity/C#, sem licença explícita): https://github.com/nmpeckham/tabletopAudio
- Howler.js: https://github.com/goldfire/howler.js
- Tone.js: https://github.com/Tonejs/Tone.js
- standardized-audio-context: https://github.com/chrisguttandin/standardized-audio-context
- `@nkzw/audio`: https://github.com/nkzw-tech/audio
- MDN Web Audio API (`setValueCurveAtTime`): https://developer.mozilla.org/en-US/docs/Web/API/AudioParam/setValueCurveAtTime
- MDN Web Audio API (`createMediaElementSource`): https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/createMediaElementSource
- MDN Web Audio API (`decodeAudioData`): https://developer.mozilla.org/en-US/docs/Web/API/BaseAudioContext/decodeAudioData
