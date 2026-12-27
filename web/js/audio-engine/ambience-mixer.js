/**
 * Controlador do canal de Ambiente (ADR-003):
 * - Ambiente base / Variantes em Decks A/B (`AudioBufferSourceNode` loop sem emenda)
 * - Intensidade global (0..1) afetando ambiente base e elementos
 * - Até 5 Elementos contextuais com fade 0,5 s
 * - Até 4 Camadas livres com ganho próprio e fade 0,5 s
 * - Cleanup estrito no `onended` + proteção de cache via `retain`/`release`
 */
import {
  dbToLinear,
  perceptualGain,
  scheduleSafeCurve,
  scheduleSafeTarget,
  scheduleSafeValue,
} from "./dsp-utils.js";

export class AmbienceMixerController {
  /**
   * @param {{
   *   ctx: AudioContext,
   *   ambienceBus: GainNode,
   *   bufferCache: import("./buffer-cache.js").BufferCache,
   *   emit: (name: string, detail: object) => void,
   *   getConfig: () => { crossfade_seconds: number }
   * }} deps
   */
  constructor({ ctx, ambienceBus, bufferCache, emit, getConfig }) {
    this.ctx = ctx;
    this.ambienceBus = ambienceBus;
    this.bufferCache = bufferCache;
    this.emit = emit;
    this.getConfig = getConfig;

    this.intensityGain = ctx.createGain();
    this.desiredIntensity = 0.75;
    this.moodSilenced = false;
    this.intensityGain.gain.value = perceptualGain(this.desiredIntensity);
    this.intensityGain.connect(ambienceBus);

    this.assetsById = new Map();
    this.environmentsById = new Map();

    this.currentEnvId = null;
    this.currentVariantKey = "normal";
    this.activeBaseDeck = null; // { source, gain, assetId }

    /** @type {Map<string, { source: AudioBufferSourceNode, gain: GainNode, assetId: string }>} */
    this.activeElements = new Map();

    /** @type {Map<number, { source: AudioBufferSourceNode, gain: GainNode, assetId: string, volume: number }>} */
    this.activeLayers = new Map();
    this._xfadeFrame = null;
    this._xfadeToken = 0;
  }

  /**
   * Atualiza o catálogo de ambientes e assets disponíveis.
   * @param {object} library - Resposta de `GET /api/library`.
   */
  setLibrary(library) {
    this.assetsById.clear();
    this.environmentsById.clear();
    for (const asset of library?.assets || []) {
      this.assetsById.set(asset.id, asset);
    }
    for (const env of library?.environments || []) {
      this.environmentsById.set(env.id, env);
    }
  }

  /**
   * Inicia um `AudioBufferSourceNode` em loop contínuo garantindo cleanup no `onended`.
   * @private
   */
  async _startLoopNode(assetId, targetGainNode, fadeSec, gainMultiplier = 1.0) {
    const asset = this.assetsById.get(assetId);
    if (!asset || !asset.available) {
      this.emit("engine:assetError", {
        assetId,
        reason: `Loop '${assetId}' indisponível no disco.`,
      });
      return null;
    }

    let buffer;
    try {
      buffer = await this.bufferCache.getOrDecode(asset.id, asset.media_url, this.ctx, {
        pin: false,
      });
    } catch (err) {
      this.emit("engine:assetError", {
        assetId,
        reason: err?.message || `Erro ao decodificar '${asset.title}'.`,
      });
      return null;
    }

    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    if (typeof asset.loop_start === "number") source.loopStart = asset.loop_start;
    if (typeof asset.loop_end === "number") source.loopEnd = asset.loop_end;

    const gain = this.ctx.createGain();
    const now = this.ctx.currentTime;
    const finalLevel = Math.max(0, gainMultiplier) * dbToLinear(asset.gain_db || 0);
    scheduleSafeValue(gain.gain, 0.0, now);

    source.connect(gain);
    gain.connect(targetGainNode);

    this.bufferCache.retain(asset.id);
    source.onended = () => {
      try {
        source.disconnect();
        gain.disconnect();
      } catch {
        // Nó já desconectado
      }
      this.bufferCache.release(asset.id);
    };

    source.start(0);
    scheduleSafeCurve(gain.gain, now, fadeSec, finalLevel, true);
    return { source, gain, assetId: asset.id };
  }

  /**
   * Encerra suavemente um nó em loop; o cleanup definitivo acontece dentro de `onended`.
   * @private
   */
  _stopLoopNode(nodeRef, fadeSec) {
    if (!nodeRef) return;
    const now = this.ctx.currentTime;
    scheduleSafeCurve(nodeRef.gain.gain, now, fadeSec, 0.0, false);
    try {
      nodeRef.source.stop(now + fadeSec + 0.05);
    } catch {
      // Source já finalizado
    }
  }

  /**
   * Emite progresso contínuo de crossfade do Ambiente para feedback visual (BUG-10).
   * @private
   */
  _emitCrossfadeProgress(fadeSec) {
    this._xfadeToken += 1;
    const token = this._xfadeToken;
    const durationMs = Math.max(80, (Number(fadeSec) || 2.0) * 1000);
    if (this._xfadeFrame && typeof cancelAnimationFrame === "function") {
      cancelAnimationFrame(this._xfadeFrame);
      this._xfadeFrame = null;
    }

    const startAt = typeof performance !== "undefined" ? performance.now() : Date.now();
    const tick = () => {
      if (token !== this._xfadeToken) return;
      const nowMs = typeof performance !== "undefined" ? performance.now() : Date.now();
      const progress = Math.min(1, (nowMs - startAt) / durationMs);
      this.emit("engine:crossfadeProgress", {
        channel: "ambience",
        progress,
        active: progress < 1,
      });
      if (progress < 1) {
        if (typeof requestAnimationFrame === "function") {
          this._xfadeFrame = requestAnimationFrame(tick);
        } else {
          setTimeout(tick, 50);
        }
      } else {
        this._xfadeFrame = null;
      }
    };
    tick();
  }

  /**
   * Troca ambiente ou variante com crossfade equal-power.
   * @param {string | null} envId - ID do ambiente (`null` encerra o ambiente base).
   * @param {"normal"|"emergency"|"no_power"} variantKey - Variante selecionada.
   */
  async setEnvironment(envId, variantKey = "normal") {
    const fadeSec = this.getConfig().crossfade_seconds ?? 3.0;
    this.currentEnvId = envId;
    this.currentVariantKey = variantKey;

    if (!envId) {
      this._stopLoopNode(this.activeBaseDeck, fadeSec);
      this.activeBaseDeck = null;
      return;
    }

    const env = this.environmentsById.get(envId);
    if (!env) return;

    const assetId = env.variants?.[variantKey] || env.variants?.normal;
    if (!assetId) return;

    const prevDeck = this.activeBaseDeck;
    const nextDeck = await this._startLoopNode(assetId, this.intensityGain, fadeSec, 1.0);
    if (prevDeck) {
      this._stopLoopNode(prevDeck, fadeSec);
    }
    this.activeBaseDeck = nextDeck;
    this._emitCrossfadeProgress(fadeSec);
  }

  /**
   * Troca diretamente o asset do Som Base ao vivo com crossfade suave,
   * respeitando o `intensityGain` (e, portanto, o Modo Silêncio).
   * @param {string | null} assetId - ID do asset (`ambience`, `variant` ou `layer`).
   */
  async setBaseAsset(assetId) {
    const fadeSec = this.getConfig().crossfade_seconds ?? 3.0;
    const prevDeck = this.activeBaseDeck;

    if (!assetId) {
      this._stopLoopNode(prevDeck, fadeSec);
      this.activeBaseDeck = null;
      return;
    }

    const nextDeck = await this._startLoopNode(assetId, this.intensityGain, fadeSec, 1.0);
    if (prevDeck) {
      this._stopLoopNode(prevDeck, fadeSec);
    }
    this.activeBaseDeck = nextDeck;
    this._emitCrossfadeProgress(fadeSec);
  }

  /**
   * Ajusta a intensidade global (0..1) do ambiente base e dos elementos.
   * Quando silenciado pelo mood (`silence`), memoriza o nível para retorno suave.
   * @param {number} intensity01 - Valor normalizado entre 0.0 e 1.0.
   */
  setIntensity(intensity01) {
    const clamped = Math.max(0, Math.min(1, Number(intensity01) || 0));
    this.desiredIntensity = clamped;
    if (this.moodSilenced) return;
    const now = this.ctx.currentTime;
    scheduleSafeTarget(this.intensityGain.gain, perceptualGain(clamped), now, 0.04);
  }

  /**
   * Silencia ou restaura suavemente Som Base + Elementos (`intensityGain`),
   * mantendo Camadas livres (slots 1–4) e SFX/Stinger intactos em `ambienceBus`.
   * @param {boolean} silenced - `true` para silenciar pelo mood `silence`.
   * @param {{ instant?: boolean }} [options] - `instant=true` evita vazamento no boot/F5.
   */
  setMoodSilenced(silenced, { instant = false } = {}) {
    this.moodSilenced = Boolean(silenced);
    const target = this.moodSilenced ? 0.0 : perceptualGain(this.desiredIntensity);
    const now = this.ctx.currentTime;
    if (instant) {
      scheduleSafeValue(this.intensityGain.gain, target, now);
      return;
    }
    // ~95% concluído em ~1.5 s (fade-out tau=0.5) / ~1.35 s (fade-in tau=0.45)
    const tau = this.moodSilenced ? 0.5 : 0.45;
    scheduleSafeTarget(this.intensityGain.gain, target, now, tau);
  }

  /**
   * Sincroniza os elementos contextuais ligados/desligados com fade de 0,5 s.
   * @param {string | null} envId - Ambiente ativo.
   * @param {string[]} activeElementIds - IDs dos elementos ligados.
   */
  async syncElements(envId, activeElementIds = []) {
    const env = envId ? this.environmentsById.get(envId) : null;
    const envElements = new Map((env?.elements || []).map((el) => [el.id, el]));
    const desired = new Set(activeElementIds.filter((id) => envElements.has(id)));

    for (const [elemId, nodeRef] of this.activeElements.entries()) {
      if (!desired.has(elemId)) {
        this._stopLoopNode(nodeRef, 0.5);
        this.activeElements.delete(elemId);
      }
    }

    for (const elemId of desired) {
      if (this.activeElements.has(elemId)) continue;
      const meta = envElements.get(elemId);
      if (!meta) continue;
      const nodeRef = await this._startLoopNode(
        meta.asset_id,
        this.intensityGain,
        0.5,
        meta.default_gain ?? 0.7
      );
      if (nodeRef) {
        this.activeElements.set(elemId, nodeRef);
      }
    }
  }

  /**
   * Sincroniza os até 4 slots de camadas livres (liga/desliga/volume).
   * @param {Array<{ slot: number, asset_id: string, volume: number, enabled: boolean }>} layerSlots
   */
  async syncLayers(layerSlots = []) {
    const desiredBySlot = new Map();
    for (const item of layerSlots) {
      if (item && item.enabled && item.asset_id) {
        desiredBySlot.set(item.slot, item);
      }
    }

    for (const [slotNum, running] of this.activeLayers.entries()) {
      const next = desiredBySlot.get(slotNum);
      if (!next || next.asset_id !== running.assetId) {
        this._stopLoopNode(running, 0.5);
        this.activeLayers.delete(slotNum);
      } else if (next.volume !== running.volume) {
        const asset = this.assetsById.get(running.assetId);
        const level = perceptualGain(next.volume) * dbToLinear(asset?.gain_db || 0);
        scheduleSafeTarget(running.gain.gain, level, this.ctx.currentTime, 0.04);
        running.volume = next.volume;
      }
    }

    for (const [slotNum, cfg] of desiredBySlot.entries()) {
      if (this.activeLayers.has(slotNum)) continue;
      const nodeRef = await this._startLoopNode(
        cfg.asset_id,
        this.ambienceBus,
        0.5,
        perceptualGain(cfg.volume)
      );
      if (nodeRef) {
        this.activeLayers.set(slotNum, { ...nodeRef, volume: cfg.volume });
      }
    }
  }
}
