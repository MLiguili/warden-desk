/**
 * Módulo UI da Topbar Global, Banner de Estado, Mixer, Pausa e Panic Mute (D1–D4, E6).
 */
import { attachWheelFineTune, updateSliderTrack } from "./slider-utils.js";
import { showToast } from "./toast.js";

/**
 * Controlador da Topbar e controles globais do mix.
 */
export class TopbarUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   engine: import("../audio-engine/index.js").AudioEngine,
   *   onUnlockSession?: () => Promise<void>,
   *   onDiscreteChange?: () => void,
   *   onContinuousChange?: () => void
   * }} deps
   */
  constructor({ store, engine, onUnlockSession, onDiscreteChange, onContinuousChange }) {
    this.store = store;
    this.engine = engine;
    this.onUnlockSession = onUnlockSession;
    this.onDiscreteChange = onDiscreteChange;
    this.onContinuousChange = onContinuousChange;

    this.btnSessionState = document.getElementById("btnSessionState");
    this.sessionStateLabel = document.getElementById("sessionStateLabel");
    this.campaignTag = document.getElementById("campaignTag");
    this.banner = document.getElementById("systemBanner");
    this.bannerText = document.getElementById("systemBannerText");
    this.bannerAction = document.getElementById("systemBannerAction");

    this.masterSlider = document.getElementById("masterSlider");
    this.masterVal = document.getElementById("masterVal");
    this.volMusic = document.getElementById("volMusic");
    this.valMusic = document.getElementById("valMusic");
    this.volAmb = document.getElementById("volAmb");
    this.valAmb = document.getElementById("valAmb");
    this.volSfx = document.getElementById("volSfx");
    this.valSfx = document.getElementById("valSfx");
    this.mixerPop = document.getElementById("mixerPopover");

    this.btnPause = document.getElementById("btnPause");
    this.pauseLabel = document.getElementById("pauseLabel");
    this.btnPanic = document.getElementById("btnPanic");
    this.panicLabel = document.getElementById("panicLabel");
    this.libAlertBadge = document.getElementById("libAlertBadge");
    this.loadingStripFill = document.getElementById("loadingStripFill");

    this._bindEvents();
  }

  /** Registra listeners de controles globais e eventos `engine:*`. @private */
  _bindEvents() {
    const handleUnlock = async () => {
      if (!this.store.state.audioLocked) return;
      if (this.onUnlockSession) {
        await this.onUnlockSession();
      } else {
        await this.engine.unlock();
      }
      showToast("Motor de áudio destravado e pronto.", "ok");
    };

    this.btnSessionState.addEventListener("click", handleUnlock);
    this.bannerAction.addEventListener("click", () => {
      if (this.store.state.session.is_panic_muted) {
        this._togglePanic();
      } else if (this.store.state.audioLocked) {
        handleUnlock();
      }
    });

    this.btnPanic.addEventListener("click", () => this._togglePanic());
    this.btnPause.addEventListener("click", () => {
      const nextPaused = !this.store.state.session.is_paused;
      this.engine.setPaused(nextPaused);
      this.store.updateSession({ is_paused: nextPaused });
      if (this.onDiscreteChange) this.onDiscreteChange();
    });

    document.getElementById("btnMixer").addEventListener("click", () => {
      this.mixerPop.classList.toggle("is-open");
    });
    document.getElementById("btnCloseMixer").addEventListener("click", () => {
      this.mixerPop.classList.remove("is-open");
    });

    const bindVol = (slider, label, key) => {
      attachWheelFineTune(slider);
      updateSliderTrack(slider);
      slider.addEventListener("input", (e) => {
        const pct = Number(e.target.value);
        label.textContent = `${Math.round(pct)}%`;
        updateSliderTrack(slider);
        const nextVols = { ...this.store.state.session.volumes, [key]: pct / 100 };
        this.engine.setVolumes(nextVols);
        this.store.updateSession({ volumes: nextVols });
        if (this.onContinuousChange) this.onContinuousChange();
      });
    };

    bindVol(this.masterSlider, this.masterVal, "master");
    bindVol(this.volMusic, this.valMusic, "music");
    bindVol(this.volAmb, this.valAmb, "ambience");
    bindVol(this.volSfx, this.valSfx, "sfx");

    this.engine.addEventListener("engine:lockChanged", (e) => {
      this.store.update({ audioLocked: Boolean(e.detail.locked), recoveryMode: false });
      this.render();
    });

    this.engine.addEventListener("engine:loadingProgress", (e) => {
      const { percent } = e.detail;
      this.store.update({ loadingPercent: percent });
      this.loadingStripFill.style.width = `${percent}%`;
      this.loadingStripFill.style.opacity = percent >= 100 ? "0" : "1";
    });

    this.engine.addEventListener("engine:assetError", (e) => {
      showToast(e.detail?.reason || "Erro ao carregar asset de áudio.", "warn");
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Alterna Panic Mute em <= 100 ms / retomada 1 s. @private */
  _togglePanic() {
    const nextPanic = !this.store.state.session.is_panic_muted;
    this.engine.setPanicMuted(nextPanic);
    this.store.updateSession({ is_panic_muted: nextPanic });
    if (this.onDiscreteChange) this.onDiscreteChange();
  }

  /** Sincroniza UI da Topbar seguindo a precedência visual do Catálogo E6. */
  render() {
    const {
      audioLocked,
      recoveryMode,
      loadingPercent,
      session,
      library,
      campaigns,
      presets,
    } = this.store.state;

    const activeCamp = campaigns.find((c) => c.id === session.active_campaign_id || c.is_active);
    if (activeCamp) {
      this.campaignTag.textContent = activeCamp.name.toUpperCase();
    }

    const vols = session.volumes || {};
    const syncSlider = (slider, label, val) => {
      const pct = Math.round((val ?? 0.75) * 200) / 2;
      if (document.activeElement !== slider) {
        slider.value = String(pct);
      }
      updateSliderTrack(slider);
      label.textContent = `${Math.round(pct)}%`;
    };
    syncSlider(this.masterSlider, this.masterVal, vols.master ?? 0.85);
    syncSlider(this.volMusic, this.valMusic, vols.music ?? 0.75);
    syncSlider(this.volAmb, this.valAmb, vols.ambience ?? 0.75);
    syncSlider(this.volSfx, this.valSfx, vols.sfx ?? 0.85);

    const errCount = library.validation?.errors?.length || 0;
    this.libAlertBadge.textContent = String(errCount);
    this.libAlertBadge.classList.toggle("is-hidden", errCount === 0);

    let audioAttr = "ready";
    if (audioLocked) audioAttr = recoveryMode ? "recovery" : "locked";
    else if (session.is_paused) audioAttr = "paused";
    document.body.setAttribute("data-audio", audioAttr);
    document.body.setAttribute("data-panic", String(Boolean(session.is_panic_muted)));

    this.banner.className = "system-banner";
    this.btnSessionState.className = "btn";

    if (session.is_panic_muted) {
      this.panicLabel.textContent = "MUTADO · RETOMAR";
      this.banner.classList.add("is-visible", "system-banner--panic");
      this.bannerText.textContent =
        "SILÊNCIO DE EMERGÊNCIA — PANIC MUTE ATIVO (TODO ÁUDIO EM 0 dB)";
      this.bannerAction.textContent = "RETOMAR ÁUDIO";
    } else {
      this.panicLabel.textContent = "PANIC MUTE";
    }

    if (audioLocked && recoveryMode) {
      this.btnSessionState.classList.add("btn--active-amber");
      this.sessionStateLabel.textContent = "RETOMAR SESSÃO";
      if (!session.is_panic_muted) {
        const activePreset = presets.find((p) => p.id === session.active_preset_id);
        const zoneId = session.combat_mode ? "combat" : session.mood_zone_id || "silence";
        const zoneMeta = (library.zones || []).find((z) => z.id === zoneId);
        const zoneLabel = (zoneMeta?.name || zoneId).toUpperCase();
        const contextLabel = activePreset
          ? `${activePreset.name} · ${zoneLabel}`
          : zoneLabel;
        this.banner.classList.add("is-visible", "system-banner--recovery");
        this.bannerText.textContent = `SESSÃO ANTERIOR RESTAURADA (${contextLabel}) — CLIQUE PARA RETOMAR O ÁUDIO.`;
        this.bannerAction.textContent = "RETOMAR SESSÃO";
      }
    } else if (audioLocked) {
      this.btnSessionState.classList.add("btn--primary");
      this.sessionStateLabel.textContent = "INICIAR SESSÃO";
      if (!session.is_panic_muted) {
        this.banner.classList.add("is-visible");
        this.bannerText.textContent =
          "ÁUDIO BLOQUEADO PELO NAVEGADOR — CLIQUE EM INICIAR SESSÃO PARA DESTRAVAR.";
        this.bannerAction.textContent = "INICIAR SESSÃO";
      }
    } else if (loadingPercent < 100) {
      this.btnSessionState.classList.add("btn--active-amber");
      this.sessionStateLabel.textContent = `CARREGANDO ${loadingPercent}%`;
    } else if (session.is_paused) {
      this.btnSessionState.classList.add("btn--active-amber");
      this.sessionStateLabel.textContent = "PAUSADO";
    } else {
      this.btnSessionState.classList.add("btn--active-green");
      this.sessionStateLabel.textContent = "ÁUDIO ATIVO";
    }

    this.pauseLabel.textContent = session.is_paused ? "RETOMAR" : "PAUSA";
    this.btnPause.classList.toggle("btn--primary", Boolean(session.is_paused));
  }
}
