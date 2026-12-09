/**
 * Motor descartável do Spike Técnico de Áudio (A5 — H1 a H7).
 * Valida arquitetura híbrida proposta no ADR-003:
 * - Streaming via HTMLAudioElement + MediaElementAudioSourceNode para música (decks A/B)
 * - AudioBufferSourceNode para loops sem emenda (ambientes, elementos, camadas) e SFX
 * - Curva equal-power (cos/sin) para crossfade
 * - Limiter (DynamicsCompressorNode) para 21 vozes simultâneas
 */

/**
 * Gera curvas de ganho equal-power (cos / sin) para crossfade sem queda de -3 dB.
 * @param {number} samples - Quantidade de pontos da curva.
 * @returns {{ fadeOut: Float32Array, fadeIn: Float32Array }}
 */
export function buildEqualPowerCurves(samples = 64) {
  const fadeOut = new Float32Array(samples);
  const fadeIn = new Float32Array(samples);
  for (let i = 0; i < samples; i += 1) {
    const t = i / (samples - 1);
    fadeOut[i] = Math.cos(t * 0.5 * Math.PI);
    fadeIn[i] = Math.sin(t * 0.5 * Math.PI);
  }
  return { fadeOut, fadeIn };
}

/**
 * Calcula o orçamento de RAM de AudioBuffers decodificados (float32, 4 bytes/sample)
 * para o kit mínimo do PRD §6 (Hipótese H7).
 * @param {number} sampleRate - Taxa de amostragem do AudioContext (ex.: 48000).
 * @returns {{ allBuffersMB: number, hybridBudgetMB: number, breakdown: Record<string, number> }}
 */
export function estimateKitMemoryMB(sampleRate = 48000) {
  const bytesPerSecStereo = sampleRate * 2 * 4; // stereo * float32
  const toMB = (sec) => Number(((sec * bytesPerSecStereo) / (1024 * 1024)).toFixed(2));

  // Kit mínimo PRD §6:
  // 20 músicas (média 240s), 6 ambientes/variantes (60s), 9 elementos (20s),
  // 3 camadas (30s), 15 SFX (3s) + 2 stingers (4s)
  const musicMB = toMB(20 * 240);
  const ambienceMB = toMB(6 * 60);
  const elementsMB = toMB(9 * 20);
  const layersMB = toMB(3 * 30);
  const sfxMB = toMB(15 * 3 + 2 * 4);

  const allBuffersMB = Number((musicMB + ambienceMB + elementsMB + layersMB + sfxMB).toFixed(2));
  // Estratégia híbrida (ADR-003): música em streaming (0 MB de AudioBuffer),
  // SFX fixo em memória + até 2 ambientes ativos + 5 elementos + 4 camadas
  const hybridActiveMB = Number((toMB(2 * 60) + toMB(5 * 20) + toMB(4 * 30) + sfxMB).toFixed(2));

  return {
    allBuffersMB,
    hybridBudgetMB: hybridActiveMB,
    breakdown: { musicMB, ambienceMB, elementsMB, layersMB, sfxMB },
  };
}

export class AudioSpikeHarness {
  /**
   * Inicializa o harness de validação técnica do motor Web Audio.
   * @param {(msg: string) => void} logger - Função de log na tela do spike.
   */
  constructor(logger) {
    this.log = logger;
    this.ctx = null;
    this.buffers = new Map();
    this.activeLoopNodes = [];
    this.activeSfxVoices = [];
    this.musicDeckIndex = 0;
    this.musicDecks = [];
    this.soakTimer = null;
    this.soakCycles = 0;
  }

  /**
   * Destrava o AudioContext no gesto do usuário e monta o grafo de barramentos.
   */
  async init() {
    if (this.ctx) {
      await this.ctx.resume();
      return;
    }

    this.ctx = new AudioContext({ latencyHint: "interactive" });
    this.musicBus = this.ctx.createGain();
    this.ambienceBus = this.ctx.createGain();
    this.sfxBus = this.ctx.createGain();
    this.masterGain = this.ctx.createGain();
    this.panicGain = this.ctx.createGain();

    this.limiter = this.ctx.createDynamicsCompressor();
    this.limiter.threshold.value = -3;
    this.limiter.knee.value = 6;
    this.limiter.ratio.value = 12;
    this.limiter.attack.value = 0.003;
    this.limiter.release.value = 0.1;

    this.musicBus.connect(this.masterGain);
    this.ambienceBus.connect(this.masterGain);
    this.sfxBus.connect(this.masterGain);
    this.masterGain.connect(this.panicGain);
    this.panicGain.connect(this.limiter);
    this.limiter.connect(this.ctx.destination);

    this._initMusicDecks();
    await this._preloadBuffers([
      "ambience_a.ogg",
      "ambience_b.ogg",
      "element_loop.ogg",
      "layer_loop.ogg",
      "sfx_ping.ogg",
    ]);

    this.log(
      `AudioContext ativo (${this.ctx.sampleRate} Hz, baseLatency=${(
        (this.ctx.baseLatency || 0) * 1000
      ).toFixed(1)} ms)`
    );
  }

  /**
   * Configura os 2 decks de streaming HTMLAudioElement para música (H1).
   */
  _initMusicDecks() {
    const urls = ["./fixtures/music_a.ogg", "./fixtures/music_b.ogg"];
    this.musicDecks = urls.map((url) => {
      const audio = new Audio(url);
      audio.loop = true;
      audio.crossOrigin = "anonymous";
      const source = this.ctx.createMediaElementSource(audio);
      const gain = this.ctx.createGain();
      gain.gain.value = 0;
      source.connect(gain);
      gain.connect(this.musicBus);
      return { audio, source, gain };
    });
  }

  /**
   * Carrega e decodifica arquivos OGG Opus em AudioBuffers para loops e SFX.
   * @param {string[]} filenames - Arquivos na pasta fixtures/.
   */
  async _preloadBuffers(filenames) {
    let totalBytes = 0;
    for (const name of filenames) {
      const res = await fetch(`./fixtures/${name}`);
      const arr = await res.arrayBuffer();
      const decoded = await this.ctx.decodeAudioData(arr);
      this.buffers.set(name, decoded);
      totalBytes += decoded.length * decoded.numberOfChannels * 4;
    }
    this.log(`Buffers decodificados: ${filenames.length} arquivos (${(totalBytes / 1048576).toFixed(2)} MB RAM)`);
  }

  /**
   * H1: Executa crossfade equal-power entre Deck A e Deck B.
   * @param {number} durationSec - Duração do crossfade (2–4 s).
   */
  async testCrossfadeH1(durationSec = 3.0) {
    const current = this.musicDecks[this.musicDeckIndex];
    const nextIdx = (this.musicDeckIndex + 1) % 2;
    const next = this.musicDecks[nextIdx];

    await next.audio.play();
    const now = this.ctx.currentTime;
    const { fadeOut, fadeIn } = buildEqualPowerCurves(64);

    current.gain.gain.cancelScheduledValues(now);
    next.gain.gain.cancelScheduledValues(now);
    current.gain.gain.setValueCurveAtTime(fadeOut, now, durationSec);
    next.gain.gain.setValueCurveAtTime(fadeIn, now, durationSec);

    setTimeout(() => {
      current.audio.pause();
      current.audio.currentTime = 0;
    }, (durationSec + 0.1) * 1000);

    this.musicDeckIndex = nextIdx;
    this.log(`[H1] Crossfade equal-power (${durationSec}s) -> Deck ${nextIdx === 0 ? "A" : "B"}`);
  }

  /**
   * H2: Inicia loop sample-accurate via AudioBufferSourceNode (10 repetições).
   */
  testSeamlessLoopH2() {
    this.stopLoops();
    const buffer = this.buffers.get("ambience_a.ogg");
    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;
    src.connect(this.ambienceBus);
    src.start(0);
    this.activeLoopNodes.push(src);
    this.log(
      `[H2] Loop AudioBuffer iniciado (${buffer.duration.toFixed(2)}s/ciclo). Escute por ~40s (10 repetições) sem clique/gap.`
    );
  }

  /**
   * H3: Mede a latência de disparo de SFX pré-carregado (meta < 50 ms).
   * @returns {number} Latência total estimada em milissegundos.
   */
  testSfxLatencyH3() {
    const t0 = performance.now();
    this._triggerSfxVoice();
    const scheduleMs = performance.now() - t0;
    const hwLatencyMs = ((this.ctx.baseLatency || 0) + (this.ctx.outputLatency || 0)) * 1000;
    const totalMs = scheduleMs + hwLatencyMs;
    const status = totalMs < 50 ? "PASS" : "FAIL";
    this.log(
      `[H3] ${status} | dispatch=${scheduleMs.toFixed(2)}ms + audioHW=${hwLatencyMs.toFixed(1)}ms = ${totalMs.toFixed(1)}ms (meta < 50ms)`
    );
    return totalMs;
  }

  /**
   * Dispara uma voz SFX respeitando pool máximo de 8 vozes com voice stealing.
   */
  _triggerSfxVoice() {
    if (this.activeSfxVoices.length >= 8) {
      const oldest = this.activeSfxVoices.shift();
      const now = this.ctx.currentTime;
      oldest.gain.gain.setTargetAtTime(0, now, 0.005);
      oldest.src.stop(now + 0.02);
    }

    const src = this.ctx.createBufferSource();
    const gain = this.ctx.createGain();
    src.buffer = this.buffers.get("sfx_ping.ogg");
    src.connect(gain);
    gain.connect(this.sfxBus);

    const voice = { src, gain };
    this.activeSfxVoices.push(voice);
    src.onended = () => {
      src.disconnect();
      gain.disconnect();
      const idx = this.activeSfxVoices.indexOf(voice);
      if (idx >= 0) this.activeSfxVoices.splice(idx, 1);
    };
    src.start(0);
  }

  /**
   * H4: Stress test de polifonia (2 músicas + 2 ambientes + 5 elementos + 4 camadas + 8 SFX = 21 vozes).
   */
  async testPolyphonyH4() {
    this.stopLoops();
    // 2 músicas
    for (const deck of this.musicDecks) {
      await deck.audio.play();
      deck.gain.gain.setValueAtTime(0.35, this.ctx.currentTime);
    }
    // 2 ambientes + 5 elementos + 4 camadas = 11 loops
    const loopPlan = [
      ["ambience_a.ogg", 0.25],
      ["ambience_b.ogg", 0.25],
      ...Array(5).fill(["element_loop.ogg", 0.12]),
      ...Array(4).fill(["layer_loop.ogg", 0.1]),
    ];
    for (const [name, vol] of loopPlan) {
      const src = this.ctx.createBufferSource();
      const gain = this.ctx.createGain();
      src.buffer = this.buffers.get(name);
      src.loop = true;
      gain.gain.value = vol;
      src.connect(gain);
      gain.connect(this.ambienceBus);
      src.start(0);
      this.activeLoopNodes.push(src);
    }
    // 8 SFX escalonados em 50 ms
    for (let i = 0; i < 8; i += 1) {
      setTimeout(() => this._triggerSfxVoice(), i * 50);
    }
    this.log("[H4] 21 vozes ativas simultaneamente (2 músicas + 2 amb + 5 elem + 4 camadas + 8 SFX).");
  }

  /**
   * H5: Executa Panic Mute (<= 100 ms) e retoma após 1.5 s com fade-in de 1 s.
   */
  testPanicMuteH5() {
    const now = this.ctx.currentTime;
    this.panicGain.gain.cancelScheduledValues(now);
    this.panicGain.gain.setTargetAtTime(0.0, now, 0.015); // ~60 ms para atingir -60 dB
    this.log("[H5] Panic Mute acionado (tau=15ms, silêncio efetivo <= 60ms). Retomada em 1.5s...");

    setTimeout(() => {
      const resumeAt = this.ctx.currentTime;
      this.panicGain.gain.cancelScheduledValues(resumeAt);
      this.panicGain.gain.setValueAtTime(0.0, resumeAt);
      this.panicGain.gain.linearRampToValueAtTime(1.0, resumeAt + 1.0);
      this.log("[H5] Retomada concluída com fade-in linear de 1.0 s.");
    }, 1500);
  }

  /**
   * H6: Inicia ou para o teste acelerado de sessão longa (ciclos a cada 2 s).
   */
  toggleSoakTestH6() {
    if (this.soakTimer) {
      clearInterval(this.soakTimer);
      this.soakTimer = null;
      this.log(`[H6] Soak test pausado após ${this.soakCycles} ciclos.`);
      return;
    }
    this.soakCycles = 0;
    this.soakTimer = setInterval(() => {
      this.soakCycles += 1;
      this._triggerSfxVoice();
      if (this.soakCycles % 5 === 0) {
        this.testCrossfadeH1(1.5);
      }
      const mem = performance.memory
        ? `${(performance.memory.usedJSHeapSize / 1048576).toFixed(2)} MB JS Heap`
        : "performance.memory indisponível";
      this.log(`[H6] Ciclo #${this.soakCycles} | vozes SFX=${this.activeSfxVoices.length} | ${mem}`);
    }, 2000);
    this.log("[H6] Soak test acelerado iniciado (1 ciclo a cada 2 s).");
  }

  /**
   * Interrompe todos os nós de loop ativos e libera referências.
   */
  stopLoops() {
    for (const src of this.activeLoopNodes) {
      try {
        src.stop();
        src.disconnect();
      } catch {
        // nó já parado
      }
    }
    this.activeLoopNodes = [];
  }
}
