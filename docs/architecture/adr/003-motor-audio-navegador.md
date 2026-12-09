# ADR-003: Motor de Áudio no Navegador

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado (validado pelo Spike A5 — H1–H5 e H7 aprovados em DSP no Chromium; H6 instrumentado) |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-004, ADR-006, ADR-007, `spike-audio.md` |

## Contexto

O áudio do Warden Desk sai diretamente do navegador (Chrome/Edge desktop) em uma mesa presencial de até 4 h contínuas (NF5). Os requisitos críticos são:
- **NF1:** Latência de SFX < 50 ms.
- **NF2:** Crossfade de música e ambiente de 2–4 s sem gap, clique ou queda de volume perceptível.
- **NF3:** Polifonia simultânea de 2 músicas + 2 ambientes + 5 elementos + 4 camadas + 8 SFX (21 vozes) sem estalos.
- **NF4:** Panic Mute ≤ 100 ms e retomada com fade-in de 1 s.
- **B6:** Loops de ambiente, elementos e camadas **sem emenda audível**.

## Opções Consideradas

1. **Web Audio API híbrida: `AudioBufferSourceNode` para loops/SFX/stingers + `MediaElementAudioSourceNode` (streaming) para faixas longas de música**
   - Loops (`ambience`, `variant`, `element`, `layer`) e `sfx`/`stinger` são decodificados em `AudioBuffer` (precisão de sample → loop 100% sem gap e latência < 10 ms).
   - Música (`music`, 3–6 min por faixa) faz streaming via `<audio>` conectado ao `MediaElementAudioSourceNode`, evitando explodir a RAM com 20+ faixas decodificadas.
2. **Tudo em `AudioBuffer`**
   - Garante precisão máxima, porém 20 faixas de música (média 4 min, estéreo, 48 kHz, float32) consomem **~920 MB de RAM** apenas para música (ver cálculo em `spike-audio.md`), além de alto tempo de decodificação.
3. **Tudo em `HTMLMediaElement` (`<audio>`)**
   - Inviável: `<audio loop>` apresenta gap audível (20–100 ms) no ponto de repetição em Chrome/Edge, violando B6/NF2, e latência inconsistente para SFX (NF1).

## Decisão

Adotar a **Opção 1 (Web Audio API Híbrida)** com arquitetura de barramentos dedicados, cache LRU de buffers e automação de ganho no relógio de áudio (`audioCtx.currentTime`).

### 1. Grafo de Áudio
- **Barramentos (GainNodes):** `MusicBus`, `AmbienceBus` (recebe Ambiente Base + Elementos × IntensityGain + Camadas), `SfxBus`.
- **Ducking:** `MusicDuckGain` entre `MusicBus` e `MasterBus` para reduzir a música em −6 dB por 2 s quando o Stinger dispara (C3).
- **Saída:** `MasterGain` → `PanicGain` → `DynamicsCompressorNode` (limiter suave de segurança contra clipping em 21 vozes simultâneas) → `audioCtx.destination`.

### 2. Estratégia por Tipo de Asset
| Tipo | Nó Web Audio | Carregamento | Motivo |
|---|---|---|---|
| `music` | `HTMLAudioElement` → `MediaElementAudioSourceNode` (2 decks A/B) | Streaming via Range requests (ADR-004), pré-carregamento da próxima faixa | Baixo uso de RAM (~5–15 MB vs. ~920 MB); crossfade controlado via `GainNode` no grafo |
| `ambience` / `variant` | `AudioBufferSourceNode` (`loop = true`) | Sob demanda + cache LRU (máx. 6 ambientes decodificados ≈ 120–180 MB) | Repetição *sample-accurate* sem gap ou clique (B6) |
| `element` / `layer` | `AudioBufferSourceNode` (`loop = true`) | Sob demanda + cache LRU (compartilhado, limite total 256 MB) | Loops curtos (10–60 s) com repetição perfeita |
| `sfx` / `stinger` | `AudioBufferSourceNode` (one-shot) | **Pré-carregados** na inicialização (kit mínimo ≈ 15–30 MB) | Disparo imediato < 15 ms (meta NF1 < 50 ms) |

### 3. Crossfade, Loops, Polifonia e Panic
- **Crossfade:** curva *equal-power* (`cos` / `sin` via `setValueCurveAtTime` com 64 pontos) entre decks A/B, eliminando o "buraco" de −3 dB no ponto médio. Duração: 2–4 s (configurável) para mood/ambiente; ≤ 1,5 s para Modo Combate.
- **Loops sem emenda:** uso de `AudioBufferSourceNode.loop = true` em arquivos OGG/Opus preparados sem silêncio de padding (ver ADR-004 e `prepare_audio.py`). Caso um asset ainda tenha leve clique nas bordas, o motor suporta `loopStart`/`loopEnd` opcionais no manifest.
- **Pool/Polifonia de SFX:** limite rígido de **8 vozes simultâneas** (*voice stealing* pela voz mais antiga com fade-out de 20 ms ao exceder 8), desconectando nós no evento `onended` para evitar vazamento de memória (NF5).
- **Panic Mute:** `panicGain.gain.setTargetAtTime(0.0, now, 0.015)` (atinge silêncio efetivo em ~60 ms ≤ 100 ms, sem clique). Retomada com `linearRampToValueAtTime(1.0, now + 1.0)`.
- **Política de Autoplay:** o `AudioContext` é criado em estado `suspended` e só é ativado (`await audioCtx.resume()`) no clique do botão **"Iniciar Sessão"** (ou **"Retomar Sessão"** após F5 — D1/D6). Antes disso, o motor emite o estado `audioLocked: true` e bloqueia disparos com feedback visual.

### 4. Orçamento de Memória e Ciclo de Vida (NF5)
- Teto de cache de `AudioBuffer` decodificados: **256 MB** (cálculo exato via `buffer.length * buffer.numberOfChannels * 4` bytes).
- Política **LRU** para `ambience`, `variant`, `element` e `layer` inativos; `sfx` e `stinger` são fixados (*pinned*) em memória.
- Todos os `AudioBufferSourceNode` são descartados e desconectados (`.disconnect()`) no `onended` ou após o fade-out completar, garantindo RAM plana em sessões de 4 h.

## Consequências

- **Positivas:** Atende simultaneamente NF1 (< 50 ms), NF2/B6 (loops sem emenda e crossfade *equal-power*), NF3 (21 vozes protegidas por limiter) e NF5 (uso controlado de RAM < 300 MB).
- **Negativas / Trade-offs:** Exige gerenciar duas trilhas de carregamento distintas (streaming para música, `AudioBuffer` para loops/SFX) e garantir CORS/Range requests limpos na rota de mídia (ADR-004).
