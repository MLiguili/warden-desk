/**
 * Pool de SFX (até 8 vozes simultâneas com voice stealing) e Stinger com ducking opcional.
 * Pré-carrega SFX/Stingers em RAM (`pinned`) para disparo < 50 ms (NF1 / ADR-003).
 */
import { cancelAutomationSafely, dbToLinear, scheduleSafeTarget } from "./dsp-utils.js";

const MAX_SFX_VOICES = 8;

export class SfxPoolController {
  /**
   * @param {{
   *   ctx: AudioContext,
   *   sfxBus: GainNode,
   *   musicDuckGain: GainNode,
   *   bufferCache: import("./buffer-cache.js").BufferCache,
   *   emit: (name: string, detail: object) => void,
   *   getConfig: () => { stinger_duck_enabled: boolean }
   * }} deps
   */
  constructor({ ctx, sfxBus, musicDuckGain, bufferCache, emit, getConfig }) {
    this.ctx = ctx;
    this.sfxBus = sfxBus;
    this.musicDuckGain = musicDuckGain;
    this.bufferCache = bufferCache;
    this.emit = emit;
    this.getConfig = getConfig;

    this.assetsById = new Map();
    /** @type {Array<{ source: AudioBufferSourceNode, gain: GainNode, assetId: string, voiceId: number, loop: boolean }>} */
    this.activeVoices = [];
    /** @type {Map<string, { source: AudioBufferSourceNode, gain: GainNode, assetId: string, voiceId: number, loop: boolean }>} */
    this.activeLoops = new Map();
    this._voiceSeq = 0;
  }

  /**
   * Atualiza o índice de SFX e Stingers e inicia pré-carregamento fixado em RAM.
   * @param {object} library - Resposta de `GET /api/library`.
   */
  setLibrary(library) {
    this.assetsById.clear();
    const toPreload = [];
    for (const asset of library?.assets || []) {
      if (asset.type === "sfx" || asset.type === "stinger") {
        this.assetsById.set(asset.id, asset);
        if (asset.available) {
          toPreload.push(asset);
        }
      }
    }
    return this.preloadAll(toPreload);
  }

  /**
   * Pré-carrega e fixa (`pin: true`) todos os SFX e Stingers emitindo `engine:loadingProgress`.
   * @param {Array<object>} assets - Lista de SFX/Stingers disponíveis.
   */
  async preloadAll(assets) {
    const total = assets.length;
    if (total === 0) {
      this.emit("engine:loadingProgress", { phase: "sfx", loaded: 0, total: 0, percent: 100 });
      return;
    }

    let loaded = 0;
    for (const asset of assets) {
      try {
        await this.bufferCache.getOrDecode(asset.id, asset.media_url, this.ctx, { pin: true });
      } catch (err) {
        this.emit("engine:assetError", {
          assetId: asset.id,
          reason: err?.message || `Erro ao pré-carregar '${asset.title}'.`,
        });
      }
      loaded += 1;
      const percent = Math.round((loaded / total) * 100);
      this.emit("engine:loadingProgress", { phase: "sfx", loaded, total, percent });
    }
  }

  /**
   * Indica se o asset informado está tocando em loop contínuo neste momento.
   * @param {string} assetId - ID do asset SFX ou Stinger.
   * @returns {boolean}
   */
  isLooping(assetId) {
    return this.activeLoops.has(assetId);
  }

  /**
   * Encerra suavemente (~0.15 s) o loop contínuo do asset informado.
   * @param {string} assetId - ID do asset em loop.
   * @param {number} [fadeSec=0.15] - Duração do fade-out em segundos.
   * @returns {boolean} `true` se havia um loop ativo e foi encerrado.
   */
  stopLoop(assetId, fadeSec = 0.15) {
    const voice = this.activeLoops.get(assetId);
    if (!voice) return false;

    this.activeLoops.delete(assetId);
    const now = this.ctx.currentTime;
    const safeFade = Math.max(0.03, Number(fadeSec) || 0.15);
    scheduleSafeTarget(voice.gain.gain, 0.0, now, safeFade / 3.5);
    try {
      voice.source.stop(now + safeFade + 0.02);
    } catch {
      // Voz já encerrada
    }
    this.emit("engine:sfxEnded", {
      assetId: voice.assetId,
      voiceId: voice.voiceId,
      loop: true,
    });
    return true;
  }

  /**
   * Dispara um SFX ou Stinger respeitando limite de 8 vozes, loop opcional e ducking.
   * @param {string} assetId - ID do asset SFX ou Stinger.
   * @param {{ loop?: boolean }} [options] - Opções de disparo (`loop: true` para ciclo contínuo).
   * @returns {{ ok: boolean, assetId: string, title: string, isStinger: boolean, duckApplied: boolean, latencyMs: number, loop: boolean, durationSec: number, voiceId: number }}
   */
  trigger(assetId, { loop = false } = {}) {
    const t0 = performance.now();
    const useLoop = Boolean(loop);
    const asset = this.assetsById.get(assetId);
    if (!asset || !asset.available) {
      this.emit("engine:assetError", {
        assetId,
        reason: `SFX '${assetId}' indisponível no disco.`,
      });
      return {
        ok: false,
        assetId,
        title: asset?.title || assetId,
        isStinger: Boolean(asset?.is_stinger),
        duckApplied: false,
        latencyMs: 0,
        loop: useLoop,
        durationSec: 0,
        voiceId: 0,
      };
    }

    if (useLoop && this.activeLoops.has(asset.id)) {
      this.stopLoop(asset.id);
    }

    const cachedBuffer = this.bufferCache.get(asset.id);
    const duckEnabled = Boolean(this.getConfig().stinger_duck_enabled ?? true);
    const duckApplied = Boolean(asset.is_stinger && asset.duck_music && duckEnabled);

    if (cachedBuffer) {
      const voice = this._playBuffer(asset, cachedBuffer, duckApplied, { loop: useLoop });
      const dispatchMs = performance.now() - t0;
      const hwMs = ((this.ctx.baseLatency || 0) + (this.ctx.outputLatency || 0)) * 1000;
      const latencyMs = Number((dispatchMs + hwMs).toFixed(2));
      const durationSec = Number(cachedBuffer.duration || asset.duration_sec || 0);
      this.emit("engine:sfxTriggered", {
        assetId: asset.id,
        title: asset.title,
        isStinger: Boolean(asset.is_stinger),
        duckApplied,
        loop: useLoop,
        durationSec,
        voiceId: voice.voiceId,
      });
      return {
        ok: true,
        assetId: asset.id,
        title: asset.title,
        isStinger: Boolean(asset.is_stinger),
        duckApplied,
        latencyMs,
        loop: useLoop,
        durationSec,
        voiceId: voice.voiceId,
      };
    }

    // Fallback caso seja disparado antes de terminar o preload do boot
    this.bufferCache
      .getOrDecode(asset.id, asset.media_url, this.ctx, { pin: true })
      .then((buffer) => {
        const voice = this._playBuffer(asset, buffer, duckApplied, { loop: useLoop });
        this.emit("engine:sfxTriggered", {
          assetId: asset.id,
          title: asset.title,
          isStinger: Boolean(asset.is_stinger),
          duckApplied,
          loop: useLoop,
          durationSec: Number(buffer.duration || asset.duration_sec || 0),
          voiceId: voice.voiceId,
        });
      })
      .catch((err) => {
        this.emit("engine:assetError", {
          assetId: asset.id,
          reason: err?.message || `Falha ao decodificar '${asset.title}'.`,
        });
      });

    return {
      ok: true,
      assetId: asset.id,
      title: asset.title,
      isStinger: Boolean(asset.is_stinger),
      duckApplied,
      latencyMs: Number((performance.now() - t0).toFixed(2)),
      loop: useLoop,
      durationSec: Number(asset.duration_sec || 0),
      voiceId: 0,
    };
  }

  /**
   * Agenda a execução imediata do buffer aplicando voice stealing e cleanup no `onended`.
   * Prioriza derrubar vozes *one-shot* antes de interromper loops ativos do usuário.
   * @private
   */
  _playBuffer(asset, buffer, duckApplied, { loop = false } = {}) {
    const now = this.ctx.currentTime;
    if (this.activeVoices.length >= MAX_SFX_VOICES) {
      const victimIdx = this.activeVoices.findIndex((v) => !v.loop);
      const [oldest] = this.activeVoices.splice(victimIdx >= 0 ? victimIdx : 0, 1);
      if (oldest) {
        if (oldest.loop && this.activeLoops.get(oldest.assetId) === oldest) {
          this.activeLoops.delete(oldest.assetId);
        }
        scheduleSafeTarget(oldest.gain.gain, 0.0, now, 0.005);
        try {
          oldest.source.stop(now + 0.02);
        } catch {
          // Voz já encerrada
        }
      }
    }

    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.loop = Boolean(loop);
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(dbToLinear(asset.gain_db || 0), now);

    source.connect(gain);
    gain.connect(this.sfxBus);

    this._voiceSeq += 1;
    const voice = { source, gain, assetId: asset.id, voiceId: this._voiceSeq, loop: Boolean(loop) };
    this.activeVoices.push(voice);
    if (voice.loop) {
      this.activeLoops.set(asset.id, voice);
    }
    this.bufferCache.retain(asset.id);

    source.onended = () => {
      try {
        source.disconnect();
        gain.disconnect();
      } catch {
        // Já desconectado
      }
      this.bufferCache.release(asset.id);
      const idx = this.activeVoices.indexOf(voice);
      if (idx >= 0) this.activeVoices.splice(idx, 1);
      if (voice.loop && this.activeLoops.get(voice.assetId) === voice) {
        this.activeLoops.delete(voice.assetId);
      }
      this.emit("engine:sfxEnded", {
        assetId: voice.assetId,
        voiceId: voice.voiceId,
        loop: voice.loop,
      });
    };

    if (duckApplied) {
      this._applyMusicDuck(now);
    }

    source.start(0);
    return voice;
  }

  /**
   * Reduz a música em -6 dB (0.501) por 2,0 s quando o Stinger dispara (C3).
   * @private
   */
  _applyMusicDuck(now) {
    const param = this.musicDuckGain.gain;
    cancelAutomationSafely(param, now);
    param.setValueAtTime(param.value, now);
    param.linearRampToValueAtTime(0.501, now + 0.05);
    param.setValueAtTime(0.501, now + 1.6);
    param.linearRampToValueAtTime(1.0, now + 2.0);
  }
}
