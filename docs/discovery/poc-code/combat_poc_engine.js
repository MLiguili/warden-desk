/**
 * Motor Web Audio descartável para comparar A/B as abordagens de Modo Combate (Issue #11).
 *
 * Grafo de áudio:
 *   MusicDecks (A/B streaming) -> MusicHeadroomGain -> CombatHighPass (BiquadFilter)
 *     -> CombatPresenceShelf (BiquadFilter) -> CombatGlueComp -> MusicDuckGain -> MasterGain
 *   CombatLayerBus (AudioBufferSourceNode loop) -> MasterGain
 *   StingerBus (AudioBufferSourceNode one-shot) -> MasterGain
 *   MasterGain -> MasterLimiter (DynamicsCompressorNode) -> destination
 */

/**
 * Cancela automações ativas mantendo o valor instantâneo para evitar `NotSupportedError`.
 * @param {AudioParam} param
 * @param {number} now
 */
function cancelAutomationSafely(param, now) {
  if (typeof param.cancelAndHoldAtTime === "function") {
    try {
      param.cancelAndHoldAtTime(now);
      return;
    } catch {
      // fallback se backend rejeitar
    }
  }
  param.cancelScheduledValues(now);
  param.setValueAtTime(param.value, now);
}

/**
 * Agenda curva equal-power segura a partir do ganho atual até `targetValue`.
 * @param {AudioParam} param
 * @param {number} now
 * @param {number} durationSec
 * @param {number} targetValue
 * @param {boolean} isFadeIn
 */
function scheduleSafeCurve(param, now, durationSec, targetValue, isFadeIn) {
  const safeDur = Math.max(0.02, Number(durationSec) || 0.02);
  cancelAutomationSafely(param, now);
  const startVal = param.value;
  if (Math.abs(targetValue - startVal) < 0.0005) {
    param.setValueAtTime(targetValue, now);
    return;
  }
  const samples = 64;
  const curve = new Float32Array(samples);
  for (let i = 0; i < samples; i += 1) {
    const t = i / (samples - 1);
    const factor = isFadeIn ? Math.sin(t * 0.5 * Math.PI) : 1 - Math.cos(t * 0.5 * Math.PI);
    curve[i] = startVal + (targetValue - startVal) * factor;
  }
  try {
    param.setValueCurveAtTime(curve, now, safeDur);
  } catch {
    param.cancelScheduledValues(now);
    param.setValueAtTime(startVal, now);
    param.linearRampToValueAtTime(targetValue, now + safeDur);
  }
}

/**
 * Converte dB em ganho linear.
 * @param {number} db
 * @returns {number}
 */
function dbToLinear(db = 0) {
  return Math.pow(10, Math.max(-36, Math.min(12, db)) / 20);
}

/**
 * Agrupamento de famílias emocionais para a Abordagem 2 e seleção de stinger.
 */
const MOOD_FAMILY_MAP = {
  routine: { family: "tactical", targetZone: "combat", preferredTrackIdx: 0, stingerIdx: 1 },
  mystery: { family: "tactical", targetZone: "combat", preferredTrackIdx: 1, stingerIdx: 2 },
  hunt: { family: "tactical", targetZone: "combat", preferredTrackIdx: 0, stingerIdx: 1 },
  horror: { family: "terror", targetZone: "panic", preferredTrackIdx: 1, stingerIdx: 0 },
  paranoia: { family: "terror", targetZone: "hunt", preferredTrackIdx: 1, stingerIdx: 3 },
  tragedy: { family: "despair", targetZone: "panic", preferredTrackIdx: 0, stingerIdx: 2 },
  isolation: { family: "despair", targetZone: "panic", preferredTrackIdx: 0, stingerIdx: 0 },
  panic: { family: "despair", targetZone: "combat", preferredTrackIdx: 1, stingerIdx: 1 },
  silence: { family: "terror", targetZone: "combat", preferredTrackIdx: 0, stingerIdx: 0 },
};

export class CombatPocEngine extends EventTarget {
  /**
   * Inicializa o motor comparativo da POC 4.
   * @param {(msg: string) => void} logger
   */
  constructor(logger) {
    super();
    this.log = logger || (() => {});
    this.ctx = null;
    this.catalog = null;
    this.buffers = new Map();

    this.decks = [];
    this.activeDeckIdx = 0;
    this._pauseTimers = [null, null];
    this._transitionToken = 0;

    this.activeOverlayNode = null;
    this.activeOverlayGain = null;
    this.activePulseLfo = null;
    this.activePulseLfoGain = null;

    this.baseMoodZone = "horror";
    this.currentMusicTrack = null;
    this.activeMode = "normal";
    this.hybridLevel = 0; // 0: Normal | 1: Tenso | 2: Combate

    this.options = {
      overlaySourceId: "synth_atonal_pulse",
      overlayVolume: 0.78,
      stingerOnEnter: true,
      dspEnabled: true,
    };
  }

  /**
   * Carrega catálogo do servidor local da POC.
   * @returns {Promise<object>}
   */
  async fetchCatalog() {
    const res = await fetch("/api/poc-catalog");
    if (!res.ok) throw new Error(`Falha ao carregar catálogo (${res.status})`);
    this.catalog = await res.json();
    return this.catalog;
  }

  /**
   * Destrava AudioContext a 48 kHz, monta o grafo DSP e gera proxy percussivo atonal.
   */
  async init() {
    if (this.ctx) {
      await this.ctx.resume();
      return;
    }

    try {
      this.ctx = new AudioContext({ sampleRate: 48000, latencyHint: "interactive" });
    } catch {
      this.ctx = new AudioContext({ latencyHint: "interactive" });
    }

    // Barramento de música + cadeia DSP adaptativa sempre conectada (sem reconexão ao vivo)
    this.musicHeadroomGain = this.ctx.createGain();
    this.combatHighPass = this.ctx.createBiquadFilter();
    this.combatHighPass.type = "highpass";
    this.combatHighPass.frequency.value = 20;
    this.combatHighPass.Q.value = 0.707;

    this.combatPresenceShelf = this.ctx.createBiquadFilter();
    this.combatPresenceShelf.type = "highshelf";
    this.combatPresenceShelf.frequency.value = 2800;
    this.combatPresenceShelf.gain.value = 0;

    this.combatGlueComp = this.ctx.createDynamicsCompressor();
    this.combatGlueComp.threshold.value = -14;
    this.combatGlueComp.ratio.value = 2.5;
    this.combatGlueComp.attack.value = 0.01;
    this.combatGlueComp.release.value = 0.15;

    this.musicDuckGain = this.ctx.createGain();
    this.combatOverlayBus = this.ctx.createGain();
    this.stingerBus = this.ctx.createGain();
    this.masterGain = this.ctx.createGain();
    this.masterGain.gain.value = 0.85;

    this.masterLimiter = this.ctx.createDynamicsCompressor();
    this.masterLimiter.threshold.value = -3;
    this.masterLimiter.knee.value = 6;
    this.masterLimiter.ratio.value = 12;
    this.masterLimiter.attack.value = 0.003;
    this.masterLimiter.release.value = 0.1;

    this.musicHeadroomGain
      .connect(this.combatHighPass)
      .connect(this.combatPresenceShelf)
      .connect(this.combatGlueComp)
      .connect(this.musicDuckGain)
      .connect(this.masterGain);

    this.combatOverlayBus.connect(this.masterGain);
    this.stingerBus.connect(this.masterGain);
    this.masterGain.connect(this.masterLimiter).connect(this.ctx.destination);

    this._initMusicDecksOnce();
    this._generateAtonalPercussionBuffer();
    await this._preloadOverlayAndStingers();

    this.log(`AudioContext pronto (${this.ctx.sampleRate} Hz). Proxy atonal e assets carregados.`);
  }

  /**
   * Cria os 2 `<audio>` e `createMediaElementSource()` uma única vez no boot.
   * @private
   */
  _initMusicDecksOnce() {
    this.decks = [0, 1].map(() => {
      const audio = new Audio();
      audio.crossOrigin = "anonymous";
      audio.loop = true;
      audio.preload = "auto";
      const source = this.ctx.createMediaElementSource(audio);
      const xfadeGain = this.ctx.createGain();
      xfadeGain.gain.value = 0.0;
      source.connect(xfadeGain).connect(this.musicHeadroomGain);
      return { audio, source, xfadeGain };
    });
  }

  /**
   * Gera um loop PCM atonal (2 compassos a 110 BPM, 4,3636 s) sem melodia/escala
   * para servir como proxy auditivo descartável de percussão industrial CC0 na POC.
   * @private
   */
  _generateAtonalPercussionBuffer() {
    const sr = this.ctx.sampleRate;
    const bpm = 110;
    const beatSec = 60 / bpm;
    const totalBeats = 8;
    const durSec = beatSec * totalBeats;
    const length = Math.round(sr * durSec);
    const buffer = this.ctx.createBuffer(2, length, sr);
    const left = buffer.getChannelData(0);
    const right = buffer.getChannelData(1);

    // Semente pseudoaleatória determinística para timbre metálico/ruído filtrado
    let seed = 1337;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 1073741823.5 - 1.0;
    };

    const addHit = (timeSec, type, gain) => {
      const startIdx = Math.floor(timeSec * sr);
      const hitLen = Math.floor((type === "kick" ? 0.24 : 0.14) * sr);
      let lp = 0;
      for (let i = 0; i < hitLen; i += 1) {
        const idx = (startIdx + i) % length;
        const t = i / sr;
        let sample = 0;
        if (type === "kick") {
          // Sub-grave atonal (pitch drop 105 Hz -> 42 Hz)
          const freq = 42 + 63 * Math.exp(-t * 28);
          const env = Math.exp(-t * 14);
          sample = Math.sin(2 * Math.PI * freq * t) * env;
        } else if (type === "clang") {
          // Impacto metálico inarmônico (FM + ruído curto)
          const mod = Math.sin(2 * Math.PI * 317 * t) * 2.4;
          const carrier = Math.sin(2 * Math.PI * 193 * t + mod);
          const env = Math.exp(-t * 24);
          sample = (carrier * 0.6 + rand() * 0.4) * env;
        } else {
          // Pulso industrial suave nos contra-tempos
          const raw = rand();
          lp = lp * 0.72 + raw * 0.28;
          sample = (raw - lp) * Math.exp(-t * 36);
        }
        left[idx] += sample * gain;
        right[idx] += sample * gain * (type === "clang" ? 0.92 : 1.0);
      }
    };

    for (let beat = 0; beat < totalBeats; beat += 1) {
      const t = beat * beatSec;
      // Kick pulsante em todos os tempos (batida tensa/cardíaca dupla no 4 e 8)
      addHit(t, "kick", beat % 2 === 0 ? 0.65 : 0.48);
      if (beat === 3 || beat === 7) {
        addHit(t + beatSec * 0.5, "kick", 0.45);
      }
      // Batida metálica industrial nos tempos 2 e 4 de cada compasso
      if (beat % 2 === 1) {
        addHit(t, "clang", 0.22);
      }
      // Subdivisão rítmica atonal em colcheias
      addHit(t + beatSec * 0.5, "tick", 0.14);
    }

    this.buffers.set("synth_atonal_pulse", buffer);
  }

  /**
   * Pré-carrega camadas atonais reais do kit M0 e os 4 stingers.
   * @private
   */
  async _preloadOverlayAndStingers() {
    if (!this.catalog) return;
    const urlsToLoad = [];
    for (const s of this.catalog.stingers || []) {
      urlsToLoad.push([s.id, s.url]);
    }
    for (const l of this.catalog.layers || []) {
      if (l.id.includes("pulso") || l.id.includes("alarme") || l.id.includes("estatica")) {
        urlsToLoad.push([l.id, l.url]);
      }
    }
    for (const e of this.catalog.elements || []) {
      if (e.id.includes("pulso") || e.id.includes("pistao")) {
        urlsToLoad.push([e.id, e.url]);
      }
    }

    await Promise.all(
      urlsToLoad.map(async ([id, url]) => {
        try {
          const res = await fetch(url);
          const buf = await this.ctx.decodeAudioData(await res.arrayBuffer());
          this.buffers.set(id, buf);
        } catch (err) {
          this.log(`[aviso] Falha ao decodificar ${id}: ${err.message}`);
        }
      })
    );
  }

  /**
   * Atualiza opções de mixagem ao vivo sem reiniciar a música.
   * @param {Partial<typeof this.options>} patch
   */
  setOptions(patch) {
    const prevOverlay = this.options.overlaySourceId;
    this.options = { ...this.options, ...patch };
    if (!this.ctx) return;

    const now = this.ctx.currentTime;
    if (this.activeOverlayGain) {
      const targetVol =
        this.activeMode === "approach1"
          ? this.options.overlayVolume
          : this.activeMode === "approach3" && this.hybridLevel === 1
            ? this.options.overlayVolume * 0.45
            : this.activeMode === "approach3" && this.hybridLevel === 2
              ? this.options.overlayVolume
              : 0;
      this.activeOverlayGain.gain.setTargetAtTime(targetVol, now, 0.08);
    }

    if (prevOverlay !== this.options.overlaySourceId && this.activeOverlayNode) {
      // Reinicia apenas a camada atonal se o usuário trocou de loop durante a escuta
      const activeTargetGain =
        this.activeMode === "approach1"
          ? this.options.overlayVolume
          : this.activeMode === "approach3" && this.hybridLevel === 1
            ? this.options.overlayVolume * 0.45
            : this.activeMode === "approach3" && this.hybridLevel === 2
              ? this.options.overlayVolume
              : 0;
      if (activeTargetGain > 0) {
        this._startOverlayLoop(this.options.overlaySourceId, activeTargetGain, 0.35);
      }
    }

    if (this.activeMode === "approach3") {
      this._applyCombatDsp(this.hybridLevel);
    }
  }

  /**
   * Seleciona o Mood Base (volta ao modo Normal tocando uma faixa real daquela zona).
   * @param {string} zoneId
   */
  async selectBaseMood(zoneId) {
    this.baseMoodZone = zoneId;
    this.activeMode = "normal";
    this.hybridLevel = 0;
    this._stopOverlayLoop(0.6);
    this._applyCombatDsp(0);

    if (zoneId === "silence") {
      this._fadeOutMusic(1.5);
      this.currentMusicTrack = null;
      this.log("[Mood Base] Zona Silêncio/Neutro selecionada.");
      this._emitTelemetry();
      return;
    }

    const tracks = this.catalog?.music_by_zone?.[zoneId] || [];
    if (!tracks.length) {
      this.log(`[aviso] Nenhuma faixa encontrada para zona '${zoneId}'.`);
      return;
    }
    await this._crossfadeMusicTo(tracks[0], 2.0);
    this.log(`[Mood Base] Tocando '${tracks[0].title}' (zona ${zoneId}).`);
    this._emitTelemetry();
  }

  /**
   * Ativa uma das abordagens comparativas sobre o Mood Base atual.
   * @param {"normal"|"baseline"|"approach1"|"approach2"|"approach3"} mode
   * @param {number} hybridLevel - 0 (Normal), 1 (Tenso), 2 (Combate)
   */
  async setComparisonMode(mode, hybridLevel = 2) {
    if (!this.ctx) {
      this.log("[aviso] Clique primeiro em 'Iniciar AudioContext'.");
      return;
    }
    const prevMode = this.activeMode;
    this.activeMode = mode;
    this.hybridLevel = mode === "approach3" ? hybridLevel : mode === "normal" ? 0 : 2;

    if (mode === "normal") {
      this._stopOverlayLoop(0.8);
      this._applyCombatDsp(0);
      await this._ensureBaseMoodPlaying(1.5);
      this.log(`[Normal] Retornou ao mood puro '${this.baseMoodZone}'.`);
      this._emitTelemetry();
      return;
    }

    if (mode === "baseline") {
      this._stopOverlayLoop(0.4);
      this._applyCombatDsp(0);
      const combatTracks = this.catalog?.music_by_zone?.combat || [];
      if (combatTracks.length) {
        await this._crossfadeMusicTo(combatTracks[0], 1.2);
      }
      this.log("[Baseline MVP] Cortou o mood atual para playlist única 'combat'.");
      this._emitTelemetry();
      return;
    }

    if (mode === "approach1") {
      await this._ensureBaseMoodPlaying(1.0);
      this._applyCombatDsp(0);
      // Atenua levemente a música base para abrir espaço à camada percussiva
      this.musicHeadroomGain.gain.setTargetAtTime(dbToLinear(-2.5), this.ctx.currentTime, 0.25);
      if (this.options.stingerOnEnter && prevMode !== "approach1") {
        this._triggerMoodStinger();
      }
      this._startOverlayLoop(this.options.overlaySourceId, this.options.overlayVolume, 0.8);
      this.log(
        `[Abordagem 1] Camada atonal '${this.options.overlaySourceId}' sobreposta ao mood '${this.baseMoodZone}'.`
      );
      this._emitTelemetry();
      return;
    }

    if (mode === "approach2") {
      this._stopOverlayLoop(0.4);
      this._applyCombatDsp(0);
      const fam = MOOD_FAMILY_MAP[this.baseMoodZone] || MOOD_FAMILY_MAP.horror;
      const pool = this.catalog?.music_by_zone?.[fam.targetZone] || [];
      const track = pool[fam.preferredTrackIdx] || pool[0];
      if (this.options.stingerOnEnter && prevMode !== "approach2") {
        this._triggerMoodStinger();
      }
      if (track) {
        await this._crossfadeMusicTo(track, 1.2);
      }
      this.log(
        `[Abordagem 2] Família '${fam.family}' -> faixa '${track?.title || "?"}' (zona ${fam.targetZone}).`
      );
      this._emitTelemetry();
      return;
    }

    if (mode === "approach3") {
      await this._ensureBaseMoodPlaying(1.0);
      this._applyCombatDsp(this.hybridLevel);
      if (this.hybridLevel === 0) {
        this._stopOverlayLoop(0.8);
        this.log("[Abordagem 3 - Nível 0: Normal] Camada desligada, DSP transparente.");
      } else if (this.hybridLevel === 1) {
        this._startOverlayLoop(this.options.overlaySourceId, this.options.overlayVolume * 0.45, 0.9);
        this.log("[Abordagem 3 - Nível 1: Tenso] HighPass 55 Hz + camada sutil + pulso de tensão.");
      } else {
        if (this.options.stingerOnEnter && !(prevMode === "approach3" && this.hybridLevel === 2)) {
          this._triggerMoodStinger();
        }
        this._startOverlayLoop(this.options.overlaySourceId, this.options.overlayVolume, 0.6);
        this.log(
          "[Abordagem 3 - Nível 2: Combate] Stinger + HighPass 95 Hz (limpa subgrave) + Shelf +3 dB + Camada ativa."
        );
      }
      this._emitTelemetry();
    }
  }

  /**
   * Garante que a faixa do mood base está tocando caso tenhamos vindo de `baseline` ou `approach2`.
   * @private
   */
  async _ensureBaseMoodPlaying(fadeSec) {
    if (this.baseMoodZone === "silence") {
      // Caso especial: se estava em silêncio e entrou em combate híbrido, usa drone subgrave
      const silenceTracks = this.catalog?.music_by_zone?.silence || [];
      if (silenceTracks.length && this.currentMusicTrack?.id !== silenceTracks[0].id) {
        await this._crossfadeMusicTo(silenceTracks[0], fadeSec);
      }
      return;
    }
    const tracks = this.catalog?.music_by_zone?.[this.baseMoodZone] || [];
    if (!tracks.length) return;
    if (this.currentMusicTrack?.id !== tracks[0].id) {
      await this._crossfadeMusicTo(tracks[0], fadeSec);
    }
  }

  /**
   * Aplica automação suave nos filtros `BiquadFilterNode` e headroom conforme o nível.
   * @param {number} level - 0 (Normal), 1 (Tenso), 2 (Combate)
   * @private
   */
  _applyCombatDsp(level) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    const activeDsp = this.options.dspEnabled && level > 0;

    if (!activeDsp) {
      this.musicHeadroomGain.gain.setTargetAtTime(1.0, now, 0.25);
      this.combatHighPass.frequency.setTargetAtTime(20, now, 0.25);
      this.combatPresenceShelf.gain.setTargetAtTime(0, now, 0.25);
      this._setPulseLfo(0);
      return;
    }

    if (level === 1) {
      this.musicHeadroomGain.gain.setTargetAtTime(dbToLinear(-1.0), now, 0.25);
      this.combatHighPass.frequency.setTargetAtTime(55, now, 0.25);
      this.combatPresenceShelf.gain.setTargetAtTime(1.5, now, 0.25);
      this._setPulseLfo(0.055);
    } else {
      this.musicHeadroomGain.gain.setTargetAtTime(dbToLinear(-2.0), now, 0.2);
      this.combatHighPass.frequency.setTargetAtTime(95, now, 0.2);
      this.combatPresenceShelf.gain.setTargetAtTime(3.0, now, 0.2);
      this._setPulseLfo(0.035);
    }
  }

  /**
   * Modula sutilmente o ganho da música com um LFO lento para criar sensação de pulso/urgência.
   * @param {number} depth
   * @private
   */
  _setPulseLfo(depth) {
    if (this.activePulseLfo) {
      try {
        this.activePulseLfo.stop();
        this.activePulseLfo.disconnect();
      } catch {
        // já parado
      }
      this.activePulseLfo = null;
    }
    if (this.activePulseLfoGain) {
      this.activePulseLfoGain.disconnect();
      this.activePulseLfoGain = null;
    }
    if (depth <= 0) return;

    const osc = this.ctx.createOscillator();
    const lfoGain = this.ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = 1.45;
    lfoGain.gain.value = depth;
    osc.connect(lfoGain).connect(this.musicHeadroomGain.gain);
    osc.start();
    this.activePulseLfo = osc;
    this.activePulseLfoGain = lfoGain;
  }

  /**
   * Inicia um loop de camada atonal sem emenda no barramento paralelo.
   * @private
   */
  _startOverlayLoop(bufferId, targetVol, fadeInSec) {
    const buffer = this.buffers.get(bufferId) || this.buffers.get("synth_atonal_pulse");
    if (!buffer) return;

    this._stopOverlayLoop(0.25);

    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;

    const gain = this.ctx.createGain();
    const now = this.ctx.currentTime;
    gain.gain.setValueAtTime(0.0, now);
    scheduleSafeCurve(gain.gain, now, fadeInSec, targetVol, true);

    src.connect(gain).connect(this.combatOverlayBus);
    src.onended = () => {
      src.disconnect();
      gain.disconnect();
    };
    src.start(0);

    this.activeOverlayNode = src;
    this.activeOverlayGain = gain;
  }

  /**
   * Faz fade-out e desconecta a camada atonal apenas no `onended`.
   * @private
   */
  _stopOverlayLoop(fadeOutSec) {
    const oldSrc = this.activeOverlayNode;
    const oldGain = this.activeOverlayGain;
    this.activeOverlayNode = null;
    this.activeOverlayGain = null;
    if (!oldSrc || !oldGain) return;

    const now = this.ctx.currentTime;
    scheduleSafeCurve(oldGain.gain, now, fadeOutSec, 0.0, false);
    try {
      oldSrc.stop(now + fadeOutSec + 0.05);
    } catch {
      // já parado
    }
  }

  /**
   * Dispara um stinger real do kit M0 coerente com a família do mood atual e aplica ducking.
   * @private
   */
  _triggerMoodStinger() {
    const stingers = this.catalog?.stingers || [];
    if (!stingers.length) return;
    const fam = MOOD_FAMILY_MAP[this.baseMoodZone] || MOOD_FAMILY_MAP.horror;
    const chosen = stingers[fam.stingerIdx % stingers.length] || stingers[0];
    const buffer = this.buffers.get(chosen.id);
    if (!buffer) return;

    const now = this.ctx.currentTime;
    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    const g = this.ctx.createGain();
    g.gain.value = 0.72;
    src.connect(g).connect(this.stingerBus);
    src.onended = () => {
      src.disconnect();
      g.disconnect();
    };
    src.start(now);

    // Ducking sutil de -5 dB por 1.8 s na música base
    cancelAutomationSafely(this.musicDuckGain.gain, now);
    this.musicDuckGain.gain.setValueAtTime(this.musicDuckGain.gain.value, now);
    this.musicDuckGain.gain.linearRampToValueAtTime(dbToLinear(-5.0), now + 0.04);
    this.musicDuckGain.gain.linearRampToValueAtTime(1.0, now + 1.8);
  }

  /**
   * Faz crossfade equal-power seguro entre Deck A e Deck B.
   * @private
   */
  async _crossfadeMusicTo(track, durationSec) {
    const token = ++this._transitionToken;
    const outIdx = this.activeDeckIdx;
    const inIdx = (this.activeDeckIdx + 1) % 2;
    const outDeck = this.decks[outIdx];
    const inDeck = this.decks[inIdx];

    if (this._pauseTimers[inIdx]) {
      clearTimeout(this._pauseTimers[inIdx]);
      this._pauseTimers[inIdx] = null;
    }

    inDeck.audio.pause();
    inDeck.audio.src = track.url;
    inDeck.audio.currentTime = 0;

    try {
      await inDeck.audio.play();
    } catch (err) {
      this.log(`[erro] Falha ao tocar '${track.title}': ${err.message}`);
      return;
    }
    if (this._transitionToken !== token) {
      inDeck.audio.pause();
      return;
    }

    const now = this.ctx.currentTime;
    scheduleSafeCurve(outDeck.xfadeGain.gain, now, durationSec, 0.0, false);
    scheduleSafeCurve(inDeck.xfadeGain.gain, now, durationSec, 1.0, true);

    this._pauseTimers[outIdx] = setTimeout(() => {
      outDeck.audio.pause();
      outDeck.audio.currentTime = 0;
      this._pauseTimers[outIdx] = null;
    }, (durationSec + 0.15) * 1000);

    this.activeDeckIdx = inIdx;
    this.currentMusicTrack = track;
  }

  /**
   * Faz fade-out suave do deck de música atual.
   * @private
   */
  _fadeOutMusic(durationSec) {
    const outIdx = this.activeDeckIdx;
    const outDeck = this.decks[outIdx];
    const now = this.ctx.currentTime;
    scheduleSafeCurve(outDeck.xfadeGain.gain, now, durationSec, 0.0, false);
    this._pauseTimers[outIdx] = setTimeout(() => {
      outDeck.audio.pause();
      outDeck.audio.currentTime = 0;
      this._pauseTimers[outIdx] = null;
    }, (durationSec + 0.15) * 1000);
  }

  /**
   * Retorna leitura instantânea de telemetria para o painel da POC.
   * @returns {object}
   */
  getTelemetry() {
    return {
      baseMoodZone: this.baseMoodZone,
      activeMode: this.activeMode,
      hybridLevel: this.hybridLevel,
      trackTitle: this.currentMusicTrack?.title || "Silêncio",
      trackAuthor: this.currentMusicTrack?.author || "—",
      highPassHz: this.combatHighPass ? Math.round(this.combatHighPass.frequency.value) : 20,
      shelfDb: this.combatPresenceShelf ? Number(this.combatPresenceShelf.gain.value.toFixed(1)) : 0,
      limiterReductionDb: this.masterLimiter ? Number(this.masterLimiter.reduction.toFixed(2)) : 0,
    };
  }

  /**
   * Emite evento de atualização de telemetria.
   * @private
   */
  _emitTelemetry() {
    this.dispatchEvent(new CustomEvent("telemetry", { detail: this.getTelemetry() }));
  }
}
