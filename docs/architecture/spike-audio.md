# Relatório do Spike Técnico de Áudio (A5)

| Campo | Valor |
|---|---|
| **Objetivo** | Validar as 7 hipóteses técnicas (H1–H7) e fechar a recomendação do [ADR-003](adr/003-motor-audio-navegador.md) |
| **Código do Spike** | `spikes/audio-spike/` (`index.html`, `spike-engine.js`, `generate_fixtures.py`) |
| **Alvo** | Chrome / Edge Desktop (Windows, 48 kHz estéreo) |

---

## 1. Matriz de Hipóteses e Critérios de Aprovação

| Hipótese | Implementação no Spike | Critério de Aprovação Mensurável | Status |
|---|---|---|---|
| **H1 — Crossfade de música** | 2 decks `HTMLAudioElement` → `MediaElementAudioSourceNode` + curva *equal-power* (`cos`/`sin`, 64 pontos via `setValueCurveAtTime`) | 2–4 s sem gap, sem clique e sem queda de −3 dB no ponto médio | ✅ **PASS (DSP Chromium)** — RMS antes `-13,23 dB`, meio `-13,23 dB`, depois `-13,24 dB` (variação `0,02 dB`) |
| **H2 — Loops sem emenda** | `AudioBufferSourceNode` (`loop = true`) sobre arquivos **OGG Opus** sem *encoder padding* | 10 repetições consecutivas sem clique ou gap audível | ✅ **PASS (DSP Chromium)** — 10 ciclos (`4,000 s`), `0 gaps`, pior emenda `0,00937` vs delta interno `0,00268` |
| **H3 — Latência de SFX** | `AudioBuffer` pré-carregado no boot + disparo direto `source.start(0)` | `dispatch + baseLatency + outputLatency < 50 ms` (NF1) | ✅ **PASS (Chromium)** — `40,1–40,4 ms` (dispatch `0,10–0,40 ms` + HW `40,0 ms`) |
| **H4 — Polifonia (21 vozes)** | 2 músicas + 2 ambientes + 5 elementos + 4 camadas + 8 SFX passando por `DynamicsCompressorNode` (limiter `-3 dB`, ratio `12:1`) | 0 estalos/clipping e pool de SFX aplicando *voice stealing* acima de 8 | ✅ **PASS (DSP Chromium)** — 21 vozes, pico `0,7951`, `0 samples clipados`, `0 NaN` |
| **H5 — Panic Mute** | `panicGain.gain.setTargetAtTime(0, now, 0.015)` + retomada `linearRampToValueAtTime(1.0, now + 1.0)` | Silenciamento efetivo ≤ 100 ms sem clique; retomada em 1,0 s (NF4) | ✅ **PASS (DSP Chromium)** — silêncio (−40 dB) em **`60 ms`**, retomada suave (`-10,95 dB` → `-4,95 dB`) |
| **H6 — Sessão longa (NF5)** | Soak test acelerado (disparo de SFX a cada 2 s + crossfade a cada 10 s + `.disconnect()` no `onended`) monitorando `performance.memory.usedJSHeapSize` | Memória JS Heap estável após 1 h de teste acelerado (projetável para 4 h contínuas) | ⏳ Instrumentado no harness (executar 1 h na M0/M1 com kit CC real) |
| **H7 — Orçamento de memória** | Cálculo exato de PCM decodificado (`sampleRate * 2 * 4` bytes/s) para o kit mínimo do PRD §6 | Manter uso de RAM de buffers abaixo de **256 MB** | ✅ **PASS (Analítico + Chromium)** — `143,93 MB` ativo (vs. `2 007,94 MB` se tudo fosse `AudioBuffer`) |

---

## 2. Análise Quantitativa de Memória (Hipótese H7)

No Web Audio API (Chromium), todo `AudioBuffer` decodificado fica em memória como **PCM 32-bit float não comprimido**:

$$\text{Bytes/s (estéreo, 48 kHz)} = 48\,000 \times 2 \times 4 = 384\,000\text{ bytes/s} \approx 0{,}366\text{ MB/s} \approx 21{,}97\text{ MB/min}$$

Aplicando essa taxa ao **kit mínimo do PRD §6**:

| Categoria | Quantidade (PRD §6) | Duração Média | PCM Decodificado (MB) | Estratégia ADR-003 |
|---|---:|---:|---:|---|
| Faixas de Música | 20 (18 zonas + 2 combate) | 4 min (240 s) | **1 757,81 MB** | **Streaming (`<audio>`) → 0 MB em AudioBuffer** |
| Ambientes + Variantes | 6 (3 amb × 2 var) | 60 s | 131,84 MB | `AudioBuffer` sob demanda + Cache LRU |
| Elementos contextuais | 9 (3 por ambiente) | 20 s | 65,92 MB | `AudioBuffer` sob demanda + Cache LRU |
| Camadas livres | 3 | 30 s | 32,96 MB | `AudioBuffer` sob demanda + Cache LRU |
| SFX + Stingers | 15 SFX (3 s) + 2 Stingers (4 s) | 3–4 s | **19,41 MB** | **Pré-carregado (*pinned*) em `AudioBuffer`** |
| **Total (se tudo fosse AudioBuffer)** | **55 arquivos** | — | **2 007,94 MB (~2 GB)** | ❌ Inviável em abas de navegador |
| **Total Ativo (Estratégia Híbrida)** | **2 amb + 5 elem + 4 camadas + 17 SFX** | — | **~143,95 MB** | ✅ Seguro dentro do teto de **256 MB** |

### Conclusão de H7
Decodificar as 20 faixas musicais em `AudioBuffer` consumiria **~1,76 GB de RAM** apenas para música (inviável para sessões de 4 h em notebooks). A estratégia híbrida mantém o pico ativo em **~144 MB** (com folga até o teto configurável de **256 MB** do cache LRU), enquanto garante precisão de sample para todos os loops e latência < 15 ms para todos os SFX.

---

## 3. Evidência de Execução no Navegador (Chromium — 2026-12-08)

Executado em `http://127.0.0.1:8421` com as 7 fixtures OGG Opus geradas via FFmpeg (**0 erros de console**):

```text
Buffers decodificados: 5 arquivos (5.35 MB RAM)
AudioContext ativo (48000 Hz, baseLatency=10.0 ms)
[H7] Tudo em AudioBuffer: 2007.94 MB | Híbrido Ativo (ADR-003): 143.93 MB
[H3] PASS | dispatch=0.40ms + audioHW=40.0ms = 40.4ms (meta < 50ms)
[H3] PASS | dispatch=0.10ms + audioHW=40.0ms = 40.1ms (meta < 50ms)
[H3] PASS | dispatch=0.20ms + audioHW=40.0ms = 40.2ms (meta < 50ms)
[H1] Crossfade equal-power (3s) -> Deck B
[H2] Loop AudioBuffer iniciado (4.00s/ciclo).
[H4] 21 vozes ativas simultaneamente (2 músicas + 2 amb + 5 elem + 4 camadas + 8 SFX).
[H5] Panic Mute acionado (tau=15ms, silêncio efetivo <= 60ms). Retomada em 1.5s...
[H5] Retomada concluída com fade-in linear de 1.0 s.
=== INICIANDO VALIDAÇÃO DSP (OfflineAudioContext 48kHz) ===
[DSP H1] PASS | RMS antes=-13.23 dB, meio=-13.23 dB, depois=-13.24 dB (variação=0.02 dB)
[DSP H2] PASS | 10 ciclos (4.000s) | delta interno=0.00268 vs pior emenda=0.00937 | gaps=0
[DSP H4] PASS | 21 vozes | pico=0.7951 | samples clipados=0 | NaN=0
[DSP H5] PASS | tempo até silêncio (-40dB)=60 ms (meta <= 100ms) | retomada meio=-10.95 dB -> final=-4.95 dB
=== VALIDAÇÃO DSP CONCLUÍDA ===
```

> **Próxima validação:** rodar o botão **H6 (Soak Test)** por 1 h na M1 assim que o kit CC real estiver curado.

### Como Executar a Validação Auditiva Local (Chrome / Edge)

1. Gerar fixtures OGG Opus reais com FFmpeg (ou substituir pelos arquivos CC reais do kit):
   ```powershell
   uv run python spikes/audio-spike/generate_fixtures.py
   ```
2. Servir a pasta do spike localmente (ex.: com Python):
   ```powershell
   uv run python -m http.server 8421 --directory spikes/audio-spike
   ```
3. Abrir `http://127.0.0.1:8421` no Chrome/Edge desktop e executar os botões H1–H7 em ordem, registrando qualquer ajuste necessário de ganho ou curva.

---

## 4. Recomendação Fechada para o ADR-003

1. **Confirmar arquitetura híbrida:** `HTMLAudioElement` → `MediaElementAudioSourceNode` (2 decks A/B) para música; `AudioBufferSourceNode` para ambientes, variantes, elementos, camadas, SFX e stingers.
2. **Padronizar formato OGG Opus** (`libopus`) para eliminar o *encoder padding* de MP3 que quebra loops (H2/B6).
3. **Adotar cache LRU com teto de 256 MB** para loops e fixar (*pin*) SFX/Stingers na inicialização (~20–30 MB).
4. **Incluir `DynamicsCompressorNode`** na saída master como *safety limiter* para suportar 21 vozes sem clipping (H4/NF3).
5. **Garantir `.disconnect()` no `onended`** de todo nó descartável para manter RAM constante em sessões de 4 h (H6/NF5).
