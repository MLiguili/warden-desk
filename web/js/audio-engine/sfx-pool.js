/**
 * Pool de SFX (até 8 vozes simultâneas com voice stealing) e Stinger com ducking opcional.
 * Pré-carrega SFX/Stingers em RAM (`pinned`) para disparo < 50 ms (NF1 / ADR-003).
 */
import { dbToLinear } from "./dsp-utils.js";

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
    /** @type {Array<{ source: AudioBufferSourceNode, gain: GainNode, assetId: string }>} */
    this.activeVoices = [];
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
   * Dispara um SFX ou Stinger respeitando limite de 8 vozes e aplicando ducking na música.
   * @param {string} assetId - ID do asset SFX ou Stinger.
   * @returns {{ ok: boolean, assetId: string, title: string, isStinger: boolean, duckApplied: boolean, latencyMs: number }}
   */
  trigger(assetId) {
    const t0 = performance.now();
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
      };
    }

    const cachedBuffer = this.bufferCache.get(asset.id);
    const duckEnabled = Boolean(this.getConfig().stinger_duck_enabled ?? true);
    const duckApplied = Boolean(asset.is_stinger && asset.duck_music && duckEnabled);

    if (cachedBuffer) {
      this._playBuffer(asset, cachedBuffer, duckApplied);
      const dispatchMs = performance.now() - t0;
      const hwMs = ((this.ctx.baseLatency || 0) + (this.ctx.outputLatency || 0)) * 1000;
      const latencyMs = Number((dispatchMs + hwMs).toFixed(2));
      this.emit("engine:sfxTriggered", {
        assetId: asset.id,
        title: asset.title,
        isStinger: Boolean(asset.is_stinger),
        duckApplied,
      });
      return {
        ok: true,
        assetId: asset.id,
        title: asset.title,
        isStinger: Boolean(asset.is_stinger),
        duckApplied,
        latencyMs,
      };
    }

    // Fallback caso seja disparado antes de terminar o preload do boot
    this.bufferCache
      .getOrDecode(asset.id, asset.media_url, this.ctx, { pin: true })
      .then((buffer) => {
        this._playBuffer(asset, buffer, duckApplied);
        this.emit("engine:sfxTriggered", {
          assetId: asset.id,
          title: asset.title,
          isStinger: Boolean(asset.is_stinger),
          duckApplied,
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
    };
  }

  /**
   * Agenda a execução imediata do buffer aplicando voice stealing e cleanup no `onended`.
   * @private
   */
  _playBuffer(asset, buffer, duckApplied) {
    const now = this.ctx.currentTime;
    if (this.activeVoices.length >= MAX_SFX_VOICES) {
      const oldest = this.activeVoices.shift();
      if (oldest) {
        oldest.gain.gain.setTargetAtTime(0.0, now, 0.005);
        try {
          oldest.source.stop(now + 0.02);
        } catch {
          // Voz já encerrada
        }
      }
    }

    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(dbToLinear(asset.gain_db || 0), now);

    source.connect(gain);
    gain.connect(this.sfxBus);

    const voice = { source, gain, assetId: asset.id };
    this.activeVoices.push(voice);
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
    };

    if (duckApplied) {
      this._applyMusicDuck(now);
    }

    source.start(0);
  }

  /**
   * Reduz a música em -6 dB (0.501) por 2,0 s quando o Stinger dispara (C3).
   * @private
   */
  _applyMusicDuck(now) {
    const param = this.musicDuckGain.gain;
    if (typeof param.cancelAndHoldAtTime === "function") {
      try {
        param.cancelAndHoldAtTime(now);
      } catch {
        param.cancelScheduledValues(now);
      }
    } else {
      param.cancelScheduledValues(now);
    }
    param.setValueAtTime(param.value, now);
    param.linearRampToValueAtTime(0.501, now + 0.05);
    param.setValueAtTime(0.501, now + 1.6);
    param.linearRampToValueAtTime(1.0, now + 2.0);
  }
}
