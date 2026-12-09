/**
 * Controlador dos Decks A/B de música em streaming (`HTMLAudioElement` -> `MediaElementAudioSourceNode`).
 * Implementa crossfade equal-power seguro, shuffle sem repetição imediata e Modo Combate.
 */
import { dbToLinear, scheduleSafeCurve, scheduleSafeValue } from "./dsp-utils.js";

export class MusicDeckController {
  /**
   * @param {{
   *   ctx: AudioContext,
   *   musicBus: GainNode,
   *   emit: (name: string, detail: object) => void,
   *   getConfig: () => { crossfade_seconds: number, combat_crossfade_seconds: number }
   * }} deps
   */
  constructor({ ctx, musicBus, emit, getConfig }) {
    this.ctx = ctx;
    this.musicBus = musicBus;
    this.emit = emit;
    this.getConfig = getConfig;

    this.decks = [];
    this.activeDeckIdx = 0;
    this.assetsById = new Map();
    this.zonesById = new Map();

    this.currentZoneId = "silence";
    this.previousZoneId = "silence";
    this.combatMode = false;
    this.currentTrackId = null;

    this._xfadeFrame = null;
    this._pauseTimers = [null, null];
    this._deckCleanups = [null, null];
    this._transitionToken = 0;

    this._initDecksOnce();
  }

  /**
   * Instancia os 2 `<audio>` e `createMediaElementSource()` uma única vez no boot (briefing §2.1).
   * @private
   */
  _initDecksOnce() {
    this.decks = [0, 1].map(() => {
      const audio = new Audio();
      audio.crossOrigin = "anonymous";
      audio.preload = "auto";
      const source = this.ctx.createMediaElementSource(audio);
      const trimGain = this.ctx.createGain();
      const xfadeGain = this.ctx.createGain();
      trimGain.gain.value = 1.0;
      xfadeGain.gain.value = 0.0;
      source.connect(trimGain);
      trimGain.connect(xfadeGain);
      xfadeGain.connect(this.musicBus);
      return { audio, source, trimGain, xfadeGain };
    });
  }

  /**
   * Atualiza o catálogo de zonas e faixas musicais.
   * @param {object} library - Resposta de `GET /api/library`.
   */
  setLibrary(library) {
    this.assetsById.clear();
    this.zonesById.clear();
    for (const asset of library?.assets || []) {
      this.assetsById.set(asset.id, asset);
    }
    for (const zone of library?.zones || []) {
      this.zonesById.set(zone.id, zone);
    }
  }

  /**
   * Seleciona próxima faixa aleatória da zona evitando repetir a atual quando houver >= 2 opções.
   * @private
   */
  _pickNextTrack(zoneId) {
    const zone = this.zonesById.get(zoneId);
    const ids = (zone?.track_ids || []).filter((id) => {
      const asset = this.assetsById.get(id);
      return asset && asset.available;
    });
    if (ids.length === 0) return null;
    if (ids.length === 1) return this.assetsById.get(ids[0]) || null;
    const pool = ids.filter((id) => id !== this.currentTrackId);
    const chosenId = pool[Math.floor(Math.random() * pool.length)] || ids[0];
    return this.assetsById.get(chosenId) || null;
  }

  /**
   * Troca a zona de mood com crossfade equal-power.
   * @param {string} zoneId - Slug da zona destino.
   * @param {{ durationSec?: number }} options - Duração opcional.
   * @returns {Promise<boolean>} `true` se houve troca/silenciamento, `false` se zona vazia.
   */
  async setMoodZone(zoneId, { durationSec } = {}) {
    if (this.combatMode) {
      this.previousZoneId = zoneId;
      return false;
    }
    const config = this.getConfig();
    const fadeSec = durationSec ?? config.crossfade_seconds ?? 3.0;

    if (zoneId === "silence") {
      this.currentZoneId = "silence";
      this.currentTrackId = null;
      this._fadeOutCurrentDeck(fadeSec);
      this.emit("engine:zoneChanged", { zoneId: "silence", combatMode: false, pending: false });
      this.emit("engine:trackChanged", {
        trackId: null,
        title: "Sem música / Drone mínimo",
        zoneId: "silence",
        author: "",
      });
      return true;
    }

    const nextTrack = this._pickNextTrack(zoneId);
    if (!nextTrack) {
      this.emit("engine:assetError", {
        assetId: zoneId,
        reason: `Zona '${zoneId}' sem faixas disponíveis.`,
      });
      return false;
    }

    this.currentZoneId = zoneId;
    this.previousZoneId = zoneId;
    this.emit("engine:zoneChanged", { zoneId, combatMode: false, pending: false });
    return this._crossfadeToTrack(nextTrack, zoneId, fadeSec);
  }

  /**
   * Ativa ou desativa o Modo Combate guardando e restaurando a zona anterior.
   * @param {boolean} enabled - Estado desejado do combate.
   * @returns {Promise<boolean>}
   */
  async setCombatMode(enabled) {
    const config = this.getConfig();
    const combatFade = config.combat_crossfade_seconds ?? 1.2;
    const normalFade = config.crossfade_seconds ?? 3.0;

    if (enabled) {
      if (!this.combatMode) {
        this.previousZoneId = this.currentZoneId;
      }
      this.combatMode = true;
      this.emit("engine:zoneChanged", {
        zoneId: "combat",
        combatMode: true,
        pending: false,
      });
      const combatTrack = this._pickNextTrack("combat");
      if (!combatTrack) {
        this.emit("engine:assetError", {
          assetId: "combat",
          reason: "Playlist de combate sem faixas disponíveis.",
        });
        return false;
      }
      return this._crossfadeToTrack(combatTrack, "combat", combatFade);
    }

    this.combatMode = false;
    const targetZone = this.previousZoneId || "silence";
    return this.setMoodZone(targetZone, { durationSec: normalFade });
  }

  /**
   * Executa crossfade do deck ativo para o deck alternativo carregando `track`.
   * @private
   */
  async _crossfadeToTrack(track, zoneId, durationSec) {
    const token = ++this._transitionToken;
    const outIdx = this.activeDeckIdx;
    const inIdx = (this.activeDeckIdx + 1) % 2;
    const outDeck = this.decks[outIdx];
    const inDeck = this.decks[inIdx];

    if (this._pauseTimers[inIdx]) {
      clearTimeout(this._pauseTimers[inIdx]);
      this._pauseTimers[inIdx] = null;
    }
    this._clearDeckListener(inIdx);

    inDeck.audio.pause();
    inDeck.audio.src = track.media_url;
    inDeck.audio.currentTime = 0;
    scheduleSafeValue(inDeck.trimGain.gain, dbToLinear(track.gain_db || 0), this.ctx.currentTime);

    const onEnded = () => {
      if (this._transitionToken !== token) return;
      const activeZone = this.combatMode ? "combat" : this.currentZoneId;
      const next = this._pickNextTrack(activeZone);
      if (next) {
        const cfg = this.getConfig();
        this._crossfadeToTrack(
          next,
          activeZone,
          this.combatMode ? cfg.combat_crossfade_seconds : cfg.crossfade_seconds
        );
      }
    };

    const onError = () => {
      this.emit("engine:assetError", {
        assetId: track.id,
        reason: `Falha ao reproduzir faixa '${track.title}'.`,
      });
    };

    inDeck.audio.addEventListener("ended", onEnded);
    inDeck.audio.addEventListener("error", onError);
    this._deckCleanups[inIdx] = () => {
      inDeck.audio.removeEventListener("ended", onEnded);
      inDeck.audio.removeEventListener("error", onError);
    };

    try {
      await inDeck.audio.play();
    } catch (err) {
      this.emit("engine:assetError", {
        assetId: track.id,
        reason: err?.message || "Erro ao iniciar reprodução de música.",
      });
      return false;
    }

    if (this._transitionToken !== token) {
      inDeck.audio.pause();
      return false;
    }

    const now = this.ctx.currentTime;
    scheduleSafeCurve(outDeck.xfadeGain.gain, now, durationSec, 0.0, false);
    scheduleSafeCurve(inDeck.xfadeGain.gain, now, durationSec, 1.0, true);

    this._schedulePauseAfterFade(outIdx, durationSec);
    this._trackCrossfadeProgress(durationSec);

    this.activeDeckIdx = inIdx;
    this.currentTrackId = track.id;
    this.emit("engine:trackChanged", {
      trackId: track.id,
      title: track.title,
      zoneId,
      author: track.credit?.author || "",
    });
    return true;
  }

  /**
   * Faz fade-out suave do deck ativo sem iniciar outra faixa (ex.: zona Silêncio).
   * @private
   */
  _fadeOutCurrentDeck(durationSec) {
    this._transitionToken += 1;
    const outIdx = this.activeDeckIdx;
    const outDeck = this.decks[outIdx];
    const now = this.ctx.currentTime;
    scheduleSafeCurve(outDeck.xfadeGain.gain, now, durationSec, 0.0, false);
    this._schedulePauseAfterFade(outIdx, durationSec);
    this._trackCrossfadeProgress(durationSec);
  }

  /**
   * Pausa o deck que saiu de cena após o término da curva de fade-out.
   * @private
   */
  _schedulePauseAfterFade(deckIdx, durationSec) {
    if (this._pauseTimers[deckIdx]) {
      clearTimeout(this._pauseTimers[deckIdx]);
    }
    this._pauseTimers[deckIdx] = setTimeout(() => {
      const deck = this.decks[deckIdx];
      deck.audio.pause();
      deck.audio.currentTime = 0;
      this._clearDeckListener(deckIdx);
      this._pauseTimers[deckIdx] = null;
    }, (durationSec + 0.15) * 1000);
  }

  /**
   * Remove event listeners antigos do elemento `<audio>` reutilizado.
   * @private
   */
  _clearDeckListener(deckIdx) {
    if (this._deckCleanups[deckIdx]) {
      this._deckCleanups[deckIdx]();
      this._deckCleanups[deckIdx] = null;
    }
  }

  /**
   * Emite eventos periódicos de progresso do crossfade para a barra da UI.
   * @private
   */
  _trackCrossfadeProgress(durationSec) {
    if (this._xfadeFrame) {
      cancelAnimationFrame(this._xfadeFrame);
      this._xfadeFrame = null;
    }
    const start = performance.now();
    const totalMs = Math.max(100, durationSec * 1000);
    const step = () => {
      const elapsed = performance.now() - start;
      const progress = Math.min(1, elapsed / totalMs);
      this.emit("engine:crossfadeProgress", {
        channel: "music",
        progress,
        active: progress < 1,
      });
      if (progress < 1) {
        this._xfadeFrame = requestAnimationFrame(step);
      } else {
        this._xfadeFrame = null;
      }
    };
    this._xfadeFrame = requestAnimationFrame(step);
  }
}
