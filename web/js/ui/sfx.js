/**
 * Módulo UI de Sons Únicos (SFX) e Stinger (Épico C / NF1).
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

    this._bindEvents();
  }

  /** Registra filtros, busca, disparo de Stinger e listener `engine:sfxTriggered`. @private */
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

    this.btnStinger.addEventListener("click", () => {
      if (this.store.state.audioLocked) {
        showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
        return;
      }
      const stinger = this._resolveActiveStinger();
      if (!stinger) {
        showToast("Nenhum stinger cadastrado na biblioteca.", "warn");
        return;
      }
      const res = this.engine.triggerSfx(stinger.id);
      if (res.ok) {
        this.btnStinger.classList.add("is-triggered");
        setTimeout(() => this.btnStinger.classList.remove("is-triggered"), 220);
      }
    });

    this.engine.addEventListener("engine:sfxTriggered", (e) => {
      const { title, isStinger, duckApplied } = e.detail;
      const suffix = isStinger && duckApplied ? " (DUCK −6dB)" : "";
      this.lastSfxLabel.textContent = `ÚLTIMO: ${String(title).toUpperCase()}${suffix}`;
    });

    this.store.addEventListener("state:changed", () => this.render());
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

    filtered.forEach((item) => {
      const pad = document.createElement("div");
      pad.className = `sfx-pad ${item.available ? "" : "is-unavailable"}`;
      pad.setAttribute("role", "button");
      pad.setAttribute("tabindex", "0");
      pad.dataset.action = "trigger-sfx";
      pad.dataset.assetId = item.id;

      const catLabel = CATEGORY_LABELS[item.category] || (item.is_stinger ? "STINGER" : "SFX");
      const statusHint = item.available ? "" : "!";
      pad.innerHTML = `
        <div class="sfx-pad-top">
          <span class="sfx-pad-meta">
            <button class="fav-star ${item.is_favorite ? "is-fav" : ""}" data-action="toggle-sfx-fav" title="Favoritar">★</button>
            <span>${catLabel}</span>
          </span>
          <span class="kbd-hint" title="Atalho reservado para Fase 2">${statusHint || "—"}</span>
        </div>
        <div class="sfx-pad-name" title="${item.title}">${item.title}</div>
      `;

      pad.querySelector(".fav-star").addEventListener("click", async (e) => {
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

      const triggerPad = () => {
        if (this.store.state.audioLocked) {
          showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
          return;
        }
        const res = this.engine.triggerSfx(item.id);
        if (res.ok) {
          pad.classList.add("is-triggered");
          setTimeout(() => pad.classList.remove("is-triggered"), 220);
        }
      };

      pad.addEventListener("click", triggerPad);
      pad.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          triggerPad();
        }
      });

      this.grid.appendChild(pad);
    });
  }
}
