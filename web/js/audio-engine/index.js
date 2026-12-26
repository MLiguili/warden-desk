/**
 * Fachada pública do Motor de Áudio Web Audio (ADR-003 / ADR-007).
 * Gerencia o grafo completo:
 *   MusicBus -> MusicDuckGain -> MasterGain
 *   AmbienceBus -> MasterGain
 *   SfxBus -> MasterGain
 *   MasterGain -> PauseGain -> PanicGain -> DynamicsCompressorNode -> destination
 */
import { AmbienceMixerController } from "./ambience-mixer.js";
import { BufferCache } from "./buffer-cache.js";
import { cancelAutomationSafely, perceptualGain, scheduleSafeTarget } from "./dsp-utils.js";
import { MusicDeckController } from "./music-deck.js";
import { SfxPoolController } from "./sfx-pool.js";

export class AudioEngine extends EventTarget {
  /**
   * Inicializa o motor em estado bloqueado (política de autoplay D1).
   */
  constructor() {
    super();
    this.isLocked = true;
    this.isPaused = false;
    this.isPanicMuted = false;

    this.ctx = null;
    this.bufferCache = new BufferCache(256 * 1024 * 1024);
    this.config = {
      crossfade_seconds: 3.0,
      combat_crossfade_seconds: 1.2,
      stinger_duck_enabled: true,
    };
    this.library = null;
    this.volumes = { master: 0.85, music: 0.75, ambience: 0.75, sfx: 0.85 };

    this.musicController = null;
    this.ambienceController = null;
    this.sfxController = null;
    this._preloadPromise = null;
  }

  /**
   * Emite um evento padronizado `engine:*` neste `EventTarget`.
   * @param {string} name - Nome do evento (ex.: `engine:lockChanged`).
   * @param {object} detail - Dados do evento.
   */
  _emit(name, detail) {
    this.dispatchEvent(new CustomEvent(name, { detail }));
  }

  /**
   * Inicializa o `AudioContext` em 48 kHz (com fallback) e constrói o grafo ADR-003.
   * @private
   */
  _ensureGraph() {
    if (this.ctx) return;

    try {
      this.ctx = new AudioContext({ sampleRate: 48000, latencyHint: "interactive" });
    } catch {
      this.ctx = new AudioContext({ latencyHint: "interactive" });
    }

    this.musicBus = this.ctx.createGain();
    this.musicDuckGain = this.ctx.createGain();
    this.ambienceBus = this.ctx.createGain();
    this.sfxBus = this.ctx.createGain();
    this.masterGain = this.ctx.createGain();
    this.pauseGain = this.ctx.createGain();
    this.panicGain = this.ctx.createGain();

    this.musicBus.gain.value = perceptualGain(this.volumes.music);
    this.musicDuckGain.gain.value = 1.0;
    this.ambienceBus.gain.value = perceptualGain(this.volumes.ambience);
    this.sfxBus.gain.value = perceptualGain(this.volumes.sfx);
    this.masterGain.gain.value = perceptualGain(this.volumes.master);
    this.pauseGain.gain.value = this.isPaused ? 0.0 : 1.0;
    this.panicGain.gain.value = this.isPanicMuted ? 0.0 : 1.0;

    this.limiter = this.ctx.createDynamicsCompressor();
    this.limiter.threshold.value = -3;
    this.limiter.knee.value = 6;
    this.limiter.ratio.value = 12;
    this.limiter.attack.value = 0.003;
    this.limiter.release.value = 0.1;

    this.musicBus.connect(this.musicDuckGain);
    this.musicDuckGain.connect(this.masterGain);
    this.ambienceBus.connect(this.masterGain);
    this.sfxBus.connect(this.masterGain);

    this.masterGain.connect(this.pauseGain);
    this.pauseGain.connect(this.panicGain);
    this.panicGain.connect(this.limiter);
    this.limiter.connect(this.ctx.destination);

    const getConfig = () => this.config;
    const emit = (name, detail) => this._emit(name, detail);

    this.musicController = new MusicDeckController({
      ctx: this.ctx,
      musicBus: this.musicBus,
      emit,
      getConfig,
    });
    this.ambienceController = new AmbienceMixerController({
      ctx: this.ctx,
      ambienceBus: this.ambienceBus,
      bufferCache: this.bufferCache,
      emit,
      getConfig,
    });
    this.sfxController = new SfxPoolController({
      ctx: this.ctx,
      sfxBus: this.sfxBus,
      musicDuckGain: this.musicDuckGain,
      bufferCache: this.bufferCache,
      emit,
      getConfig,
    });

    if (this.library) {
      this.musicController.setLibrary(this.library);
      this.ambienceController.setLibrary(this.library);
      this._preloadPromise = this.sfxController.setLibrary(this.library);
    }
  }

  /**
   * Destrava o `AudioContext` no gesto do usuário e inicia pré-carregamento de SFX.
   */
  async unlock() {
    this._ensureGraph();
    await this.ctx.resume();
    this.isLocked = false;
    this._emit("engine:lockChanged", { locked: false });
    if (this._preloadPromise) {
      await this._preloadPromise;
    }
  }

  /**
   * Atualiza configurações de crossfade e ducking em tempo real.
   * @param {{ crossfade_seconds?: number, combat_crossfade_seconds?: number, stinger_duck_enabled?: boolean }} cfg
   */
  setConfig(cfg) {
    this.config = { ...this.config, ...cfg };
  }

  /**
   * Alimenta o motor com o catálogo carregado de `GET /api/library`.
   * @param {object} library - Catálogo consolidado.
   */
  setLibrary(library) {
    this.library = library;
    if (!this.ctx) return;
    this.musicController.setLibrary(library);
    this.ambienceController.setLibrary(library);
    this._preloadPromise = this.sfxController.setLibrary(library);
  }

  /**
   * Seleciona zona da Roda de Mood (quando desbloqueado).
   * Na zona `silence` (fora de combate), silencia também Som Base + Elementos.
   * @param {string} zoneId - Slug da zona.
   * @returns {Promise<boolean>}
   */
  async setMoodZone(zoneId) {
    if (this.isLocked || !this.musicController) return false;
    const changed = await this.musicController.setMoodZone(zoneId);
    if (!this.musicController.combatMode && this.ambienceController) {
      this.ambienceController.setMoodSilenced(this.musicController.currentZoneId === "silence");
    }
    return changed;
  }

  /**
   * Ativa ou desativa o Modo Combate.
   * Combate sempre restaura Som Base + Elementos; ao sair, respeita se voltou a `silence`.
   * @param {boolean} enabled
   * @returns {Promise<boolean>}
   */
  async setCombatMode(enabled) {
    if (this.isLocked || !this.musicController) return false;
    const nextCombat = Boolean(enabled);
    if (nextCombat && this.ambienceController) {
      this.ambienceController.setMoodSilenced(false);
    }
    const result = await this.musicController.setCombatMode(nextCombat);
    if (!nextCombat && this.ambienceController) {
      this.ambienceController.setMoodSilenced(this.musicController.currentZoneId === "silence");
    }
    return result;
  }

  /**
   * Seleciona ambiente e variante de estado da nave.
   * @param {string | null} envId
   * @param {"normal"|"emergency"|"no_power"} variantKey
   */
  async setEnvironment(envId, variantKey = "normal") {
    if (this.isLocked || !this.ambienceController) return;
    await this.ambienceController.setEnvironment(envId, variantKey);
  }

  /**
   * Troca diretamente o Som Base ao vivo com crossfade suave (Issue #15).
   * @param {string | null} assetId - ID do asset (`ambience`, `variant` ou `layer`).
   */
  async setBaseAsset(assetId) {
    if (this.isLocked || !this.ambienceController) return;
    await this.ambienceController.setBaseAsset(assetId);
  }

  /**
   * Ajusta a intensidade global (0..1) do ambiente base e elementos.
   * @param {number} intensity01
   */
  setIntensity(intensity01) {
    if (!this.ambienceController) return;
    this.ambienceController.setIntensity(intensity01);
  }

  /**
   * Sincroniza os elementos contextuais ligados do ambiente atual.
   * @param {string | null} envId
   * @param {string[]} activeElementIds
   */
  async syncElements(envId, activeElementIds) {
    if (this.isLocked || !this.ambienceController) return;
    await this.ambienceController.syncElements(envId, activeElementIds);
  }

  /**
   * Sincroniza os 4 slots de camadas livres.
   * @param {Array<object>} layerSlots
   */
  async syncLayers(layerSlots) {
    if (this.isLocked || !this.ambienceController) return;
    await this.ambienceController.syncLayers(layerSlots);
  }

  /**
   * Dispara um SFX ou Stinger síncrono (< 50 ms).
   * @param {string} assetId
   */
  triggerSfx(assetId) {
    if (this.isLocked || !this.sfxController) {
      return { ok: false, assetId, title: assetId, isStinger: false, duckApplied: false, latencyMs: 0 };
    }
    return this.sfxController.trigger(assetId);
  }

  /**
   * Ajusta os volumes dos 3 canais + Master sem cliques.
   * @param {{ master?: number, music?: number, ambience?: number, sfx?: number }} volumes
   */
  setVolumes(volumes) {
    this.volumes = { ...this.volumes, ...volumes };
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    scheduleSafeTarget(this.masterGain.gain, perceptualGain(this.volumes.master), now, 0.03);
    scheduleSafeTarget(this.musicBus.gain, perceptualGain(this.volumes.music), now, 0.03);
    scheduleSafeTarget(this.ambienceBus.gain, perceptualGain(this.volumes.ambience), now, 0.03);
    scheduleSafeTarget(this.sfxBus.gain, perceptualGain(this.volumes.sfx), now, 0.03);
  }

  /**
   * Pausa ou retoma todo o áudio com fade suave de 0,5 s (D3).
   * @param {boolean} paused
   */
  setPaused(paused) {
    this.isPaused = Boolean(paused);
    if (this.ctx) {
      const now = this.ctx.currentTime;
      cancelAutomationSafely(this.pauseGain.gain, now);
      this.pauseGain.gain.linearRampToValueAtTime(this.isPaused ? 0.0 : 1.0, now + 0.5);
    }
    this._emit("engine:stateChanged", {
      paused: this.isPaused,
      panicMuted: this.isPanicMuted,
    });
  }

  /**
   * Silencia tudo em <= 100 ms (`tau = 15 ms`) ou retoma com fade-in linear de 1,0 s (D4 / NF4).
   * @param {boolean} muted
   */
  setPanicMuted(muted) {
    this.isPanicMuted = Boolean(muted);
    if (this.ctx) {
      const now = this.ctx.currentTime;
      cancelAutomationSafely(this.panicGain.gain, now);
      if (this.isPanicMuted) {
        this.panicGain.gain.setTargetAtTime(0.0, now, 0.015);
      } else {
        this.panicGain.gain.linearRampToValueAtTime(1.0, now + 1.0);
      }
    }
    this._emit("engine:stateChanged", {
      paused: this.isPaused,
      panicMuted: this.isPanicMuted,
    });
  }

  /**
   * Aplica um snapshot completo de estado (usado em Preset de Cena e Retomar Sessão).
   * @param {object} snapshot - Objeto compatível com `SessionStateDTO`.
   */
  async applyFullState(snapshot) {
    if (!snapshot) return;
    if (snapshot.volumes) {
      this.setVolumes(snapshot.volumes);
    }
    if (typeof snapshot.intensity === "number") {
      this.setIntensity(snapshot.intensity);
    }
    this.setPaused(Boolean(snapshot.is_paused));
    this.setPanicMuted(Boolean(snapshot.is_panic_muted));

    if (this.isLocked) return;

    if (this.musicController && snapshot.previous_mood_zone_id) {
      this.musicController.previousZoneId = snapshot.previous_mood_zone_id;
    }

    const shouldSilenceAmbience =
      !snapshot.combat_mode && (snapshot.mood_zone_id || "silence") === "silence";
    if (this.ambienceController) {
      this.ambienceController.setMoodSilenced(shouldSilenceAmbience, {
        instant: shouldSilenceAmbience,
      });
    }

    const tasks = [];
    if (snapshot.combat_mode) {
      tasks.push(this.setCombatMode(true));
    } else {
      tasks.push(this.setMoodZone(snapshot.mood_zone_id || "silence"));
    }

    tasks.push(this.setEnvironment(snapshot.environment_id || null, snapshot.variant_key || "normal"));
    tasks.push(this.syncElements(snapshot.environment_id || null, snapshot.active_element_ids || []));
    tasks.push(this.syncLayers(snapshot.active_layers || []));

    await Promise.all(tasks);
  }
}
