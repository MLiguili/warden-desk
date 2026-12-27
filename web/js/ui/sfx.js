/**
 * Módulo UI de Sons Únicos (SFX) e Stinger (Épico C / NF1 / Issue #17).
 * Inclui preenchimento visual do tempo real de reprodução e toggle temporário de Loop.
 */
import { showToast } from "./toast.js";

const CATEGORY_LABELS = {
  ship_mech: "NAVE",
  alert_combat: "ALERTA",
  creature_horror: "CRIAT.",
  human: "HUMANO",
  ambience: "AMB.",
};

/**
 * Controlador da grade de SFX e do botão Stinger dedicado.
 */
export class SfxUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   engine: import("../audio-engine/index.js").AudioEngine,
   *   api: import("../api-client.js").ApiClient
   * }} deps
   */
  constructor({ store, engine, api }) {
    this.store = store;
    this.engine = engine;
    this.api = api;

    this.grid = document.getElementById("sfxGrid");
    this.searchInput = document.getElementById("sfxSearch");
    this.btnStinger = document.getElementById("btnStinger");
    this.stingerLabel = document.getElementById("stingerLabel");
    this.lastSfxLabel = document.getElementById("lastSfxLabel");

    /** @type {Set<string>} IDs com toggle de Loop armado (temporário na sessão). */
    this.loopEnabledIds = new Set();
    /** @type {Map<string, { voiceId: number, loop: boolean, startMs: number, durationSec: number }>} */
    this.playbackState = new Map();

    this._bindEvents();
  }

  /** Registra filtros, busca, disparo de Stinger e eventos de ciclo do SFX. @private */
  _bindEvents() {
    document.querySelectorAll("#sfxChips .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("#sfxChips .chip").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        this.store.update({ sfxCategoryFilter: chip.dataset.cat });
        this.render();
      });
    });

    this.searchInput.addEventListener("input", (e) => {
      this.store.update({ sfxSearchQuery: e.target.value });
      this.render();
    });

    this.btnStinger.addEventListener("click", () => this.triggerActiveStinger());

    this.engine.addEventListener("engine:sfxTriggered", (e) => {
      const { assetId, title, isStinger, duckApplied, loop, durationSec, voiceId } = e.detail;
      const suffix = isStinger && duckApplied ? " (DUCK −6dB)" : loop ? " (LOOP)" : "";
      this.lastSfxLabel.textContent = `ÚLTIMO: ${String(title).toUpperCase()}${suffix}`;

      const safeDur = Math.max(0.1, Number(durationSec) || 0.5);
      this.playbackState.set(assetId, {
        voiceId: Number(voiceId) || 0,
        loop: Boolean(loop),
        startMs: performance.now(),
        durationSec: safeDur,
      });
      this._applyProgressToPad(assetId, safeDur, Boolean(loop), 0);
    });

    this.engine.addEventListener("engine:sfxEnded", (e) => {
      const { assetId, voiceId, loop } = e.detail;
      const active = this.playbackState.get(assetId);
      if (!active) return;
      if (active.voiceId && voiceId && active.voiceId !== voiceId) return;
      if (!loop && active.loop) return;

      this.playbackState.delete(assetId);
      this._clearProgressFromPad(assetId);
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Localiza o card `.sfx-pad` renderizado para um `assetId`. @private */
  _findPad(assetId) {
    return [...this.grid.querySelectorAll(".sfx-pad")].find(
      (el) => el.dataset.assetId === assetId
    );
  }

  /** Aplica/reinicia a animação linear GPU de preenchimento no card. @private */
  _applyProgressToPad(assetId, durationSec, isLoop, elapsedSec = 0) {
    const pad = this._findPad(assetId);
    if (!pad) return;
    const progressEl = pad.querySelector(".sfx-pad-progress");
    pad.classList.add("is-playing");
    pad.classList.toggle("is-looping", isLoop);
    if (!progressEl) return;

    const safeDur = Math.max(0.1, durationSec);
    const delay = isLoop ? -(elapsedSec % safeDur) : -Math.min(elapsedSec, safeDur);
    progressEl.style.animation = "none";
    void progressEl.offsetWidth;
    progressEl.style.animation = `sfx-progress-fill ${safeDur}s linear ${delay}s ${
      isLoop ? "infinite" : "1"
    } forwards`;
  }

  /** Remove o preenchimento visual e estado ativo de um card ao finalizar/parar. @private */
  _clearProgressFromPad(assetId) {
    const pad = this._findPad(assetId);
    if (!pad) return;
    pad.classList.remove("is-playing", "is-looping");
    const progressEl = pad.querySelector(".sfx-pad-progress");
    if (progressEl) {
      progressEl.style.animation = "none";
    }
  }

  /**
   * Retorna os até 9 primeiros SFX/Stingers favoritos para os atalhos `1`–`9`.
   * @returns {Array<object>}
   */
  getFavoriteAssets() {
    const { library } = this.store.state;
    const all = [...(library.sfx || []), ...(library.stingers || [])];
    return all.filter((item) => item.is_favorite).slice(0, 9);
  }

  /**
   * Dispara o Stinger ativo respeitando bloqueio de autoplay (botão e tecla `S`).
   */
  triggerActiveStinger() {
    if (this.store.state.audioLocked) {
      showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
      return;
    }
    const stinger = this._resolveActiveStinger();
    if (!stinger) {
      showToast("Nenhum stinger cadastrado na biblioteca.", "warn");
      return;
    }
    const res = this.engine.triggerSfx(stinger.id, { loop: false });
    if (res.ok) {
      this.btnStinger.classList.add("is-triggered");
      setTimeout(() => this.btnStinger.classList.remove("is-triggered"), 220);
    }
  }

  /**
   * Dispara um SFX/Stinger pelo ID respeitando `audioLocked` e o toggle de Loop.
   * @param {string} assetId
   */
  triggerById(assetId) {
    if (this.store.state.audioLocked) {
      showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
      return;
    }
    if (this.loopEnabledIds.has(assetId)) {
      if (this.engine.isSfxLooping(assetId)) {
        this.engine.stopSfxLoop(assetId);
        return;
      }
      this.engine.triggerSfx(assetId, { loop: true });
      return;
    }
    const res = this.engine.triggerSfx(assetId, { loop: false });
    const pad = this._findPad(assetId);
    if (res.ok && pad) {
      pad.classList.add("is-triggered");
      setTimeout(() => pad.classList.remove("is-triggered"), 220);
    }
  }

  /** Determina o stinger ativo na sessão ou fallback para primeiro stinger da biblioteca. @private */
  _resolveActiveStinger() {
    const { library, session } = this.store.state;
    const stingers = library.stingers || [];
    if (session.stinger_asset_id) {
      const found = stingers.find((s) => s.id === session.stinger_asset_id);
      if (found) return found;
    }
    return stingers[0] || null;
  }

  /** Renderiza a grade de pads SFX e rótulo do botão Stinger. */
  render() {
    const { library, sfxCategoryFilter, sfxSearchQuery } = this.store.state;
    const items = [...(library.sfx || []), ...(library.stingers || [])];
    const query = (sfxSearchQuery || "").trim().toLowerCase();

    const activeStinger = this._resolveActiveStinger();
    this.stingerLabel.textContent = activeStinger
      ? `STINGER — ${activeStinger.title.toUpperCase()}`
      : "STINGER (SEM ASSET)";
    this.btnStinger.disabled = !activeStinger || !activeStinger.available;

    const filtered = items.filter((item) => {
      const matchCat =
        sfxCategoryFilter === "all" ||
        (sfxCategoryFilter === "fav" && item.is_favorite) ||
        item.category === sfxCategoryFilter;
      const matchQuery =
        !query ||
        item.title.toLowerCase().includes(query) ||
        (item.tags || []).some((t) => t.toLowerCase().includes(query));
      return matchCat && matchQuery;
    });

    this.grid.innerHTML = "";
    if (filtered.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Nenhum SFX encontrado para o filtro atual.";
      this.grid.appendChild(empty);
      return;
    }

    const nowMs = performance.now();
    const favShortcutMap = new Map(
      this.getFavoriteAssets().map((favItem, idx) => [favItem.id, String(idx + 1)])
    );
    filtered.forEach((item) => {
      const isLoopArmed = this.loopEnabledIds.has(item.id);
      const pad = document.createElement("div");
      pad.className = `sfx-pad ${item.available ? "" : "is-unavailable"}`;
      pad.setAttribute("role", "button");
      pad.setAttribute("tabindex", "0");
      pad.dataset.action = "trigger-sfx";
      pad.dataset.assetId = item.id;

      const progressEl = document.createElement("div");
      progressEl.className = "sfx-pad-progress";
      progressEl.setAttribute("aria-hidden", "true");

      const topRow = document.createElement("div");
      topRow.className = "sfx-pad-top";

      const metaSpan = document.createElement("span");
      metaSpan.className = "sfx-pad-meta";

      const favBtn = document.createElement("button");
      favBtn.type = "button";
      favBtn.className = `fav-star ${item.is_favorite ? "is-fav" : ""}`;
      favBtn.dataset.action = "toggle-sfx-fav";
      favBtn.title = "Favoritar";
      favBtn.textContent = "★";

      const catSpan = document.createElement("span");
      const catLabel = CATEGORY_LABELS[item.category] || (item.is_stinger ? "STINGER" : "SFX");
      catSpan.textContent = item.available ? catLabel : `! ${catLabel}`;

      metaSpan.append(favBtn, catSpan);

      const loopBtn = document.createElement("button");
      loopBtn.type = "button";
      loopBtn.className = `sfx-loop-toggle ${isLoopArmed ? "is-active" : ""}`;
      loopBtn.dataset.action = "toggle-sfx-loop";
      loopBtn.setAttribute("role", "checkbox");
      loopBtn.setAttribute("aria-checked", String(isLoopArmed));
      loopBtn.setAttribute("aria-label", `Repetir ${item.title} em loop`);
      loopBtn.title = isLoopArmed
        ? "Loop ativado (temporário na sessão) — clique para desativar"
        : "Ativar loop contínuo para este SFX";
      loopBtn.textContent = "∞";

      const rightActions = document.createElement("span");
      rightActions.className = "sfx-pad-actions";
      const shortcutDigit = favShortcutMap.get(item.id);
      if (shortcutDigit) {
        const kbdEl = document.createElement("kbd");
        kbdEl.className = "kbd-hint sfx-kbd-badge";
        kbdEl.title = `Atalho: tecla ${shortcutDigit}`;
        kbdEl.textContent = shortcutDigit;
        rightActions.appendChild(kbdEl);
      }
      rightActions.appendChild(loopBtn);

      topRow.append(metaSpan, rightActions);

      const nameEl = document.createElement("div");
      nameEl.className = "sfx-pad-name";
      nameEl.title = item.title;
      nameEl.textContent = item.title;

      pad.append(progressEl, topRow, nameEl);

      favBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const nextFav = !item.is_favorite;
        try {
          await this.api.setFavorite("sfx", item.id, nextFav);
          const updateList = (list) =>
            (list || []).map((entry) =>
              entry.id === item.id ? { ...entry, is_favorite: nextFav } : entry
            );
          this.store.update({
            library: {
              ...this.store.state.library,
              sfx: updateList(this.store.state.library.sfx),
              stingers: updateList(this.store.state.library.stingers),
              assets: updateList(this.store.state.library.assets),
            },
          });
        } catch (err) {
          showToast(err.message || "Falha ao salvar favorito.", "warn");
        }
      });

      loopBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const nextLoop = !this.loopEnabledIds.has(item.id);
        if (nextLoop) {
          this.loopEnabledIds.add(item.id);
        } else {
          this.loopEnabledIds.delete(item.id);
          if (this.engine.isSfxLooping(item.id)) {
            this.engine.stopSfxLoop(item.id);
          }
        }
        loopBtn.classList.toggle("is-active", nextLoop);
        loopBtn.setAttribute("aria-checked", String(nextLoop));
        loopBtn.title = nextLoop
          ? "Loop ativado (temporário na sessão) — clique para desativar"
          : "Ativar loop contínuo para este SFX";
      });

      const triggerPad = () => this.triggerById(item.id);

      pad.addEventListener("click", triggerPad);
      pad.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          triggerPad();
        }
      });

      this.grid.appendChild(pad);

      const running = this.playbackState.get(item.id);
      if (running) {
        const elapsedSec = Math.max(0, (nowMs - running.startMs) / 1000);
        if (running.loop || elapsedSec < running.durationSec) {
          this._applyProgressToPad(item.id, running.durationSec, running.loop, elapsedSec);
        } else {
          this.playbackState.delete(item.id);
        }
      }
    });
  }
}
