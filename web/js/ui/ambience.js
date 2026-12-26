/**
 * Módulo UI de Ambiente, Variantes, Intensidade, 5 Elementos e 4 Camadas Livres (Épico B).
 */
import { attachWheelFineTune, updateSliderTrack } from "./slider-utils.js";
import { showToast } from "./toast.js";

const CATEGORY_LABELS = {
  ship: "NAVE",
  station: "ESTAÇÃO",
  surface: "SUPERFÍCIE",
  custom: "CUSTOM",
};

/**
 * Controlador de interface do Módulo B (Ambiente & Camadas).
 */
export class AmbienceUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   engine: import("../audio-engine/index.js").AudioEngine,
   *   api: import("../api-client.js").ApiClient,
   *   onDiscreteChange?: () => void,
   *   onContinuousChange?: () => void
   * }} deps
   */
  constructor({ store, engine, api, onDiscreteChange, onContinuousChange }) {
    this.store = store;
    this.engine = engine;
    this.api = api;
    this.onDiscreteChange = onDiscreteChange;
    this.onContinuousChange = onContinuousChange;

    this.ambNameEl = document.getElementById("ambName");
    this.ambCategoryEl = document.getElementById("ambCategory");
    this.ambSilencedBadge = document.getElementById("ambSilencedBadge");
    this.ambXfadeMeta = document.getElementById("ambXfadeMeta");
    this.elementsGrid = document.getElementById("elementsGrid");
    this.layersGrid = document.getElementById("layersGrid");
    this.intensitySlider = document.getElementById("intensitySlider");
    this.intensityVal = document.getElementById("intensityVal");
    this.ambDrawer = document.getElementById("ambCatalogDrawer");
    this.ambCatalogList = document.getElementById("ambCatalogList");
    this.ambSearchInput = document.getElementById("ambSearch");
    this.layerDrawer = document.getElementById("layerSelectorDrawer");
    this.layerCatalogList = document.getElementById("layerCatalogList");
    this._lastLayersStructureKey = "";

    this._bindEvents();
  }

  /** Registra listeners de variantes, intensidade e drawers T2/T3. @private */
  _bindEvents() {
    document.querySelectorAll("#variantControl .seg-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (btn.disabled) return;
        const variant = btn.dataset.variant;
        this.store.updateSession({ variant_key: variant });
        await this.engine.setEnvironment(this.store.state.session.environment_id, variant);
        if (this.onDiscreteChange) this.onDiscreteChange();
      });
    });

    attachWheelFineTune(this.intensitySlider);
    updateSliderTrack(this.intensitySlider);
    this.intensitySlider.addEventListener("input", (e) => {
      const pct = Number(e.target.value);
      const val = pct / 100;
      this.intensityVal.textContent = `${Math.round(pct)}%`;
      updateSliderTrack(this.intensitySlider);
      this.engine.setIntensity(val);
      this.store.updateSession({ intensity: val });
      if (this.onContinuousChange) this.onContinuousChange();
    });

    document.getElementById("btnOpenAmbCatalog").addEventListener("click", () => {
      this.renderCatalog();
      this.ambDrawer.classList.add("is-open");
      this.layerDrawer.classList.remove("is-open");
    });

    document.getElementById("btnCloseAmbCatalog").addEventListener("click", () => {
      this.ambDrawer.classList.remove("is-open");
    });

    document.getElementById("btnCloseLayerDrawer").addEventListener("click", () => {
      this.layerDrawer.classList.remove("is-open");
    });

    document.querySelectorAll("#ambCatChips .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("#ambCatChips .chip").forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        this.store.update({ ambCategoryFilter: chip.dataset.acat });
        this.renderCatalog();
      });
    });

    this.ambSearchInput?.addEventListener("input", (e) => {
      this.store.update({ ambSearchQuery: e.target.value });
      this.renderCatalog();
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Renderiza ambiente ativo, variantes, 5 elementos e 4 slots de camada. */
  render() {
    const { session, library } = this.store.state;
    const environments = library.environments || [];
    const currentEnv = environments.find((env) => env.id === session.environment_id) || null;

    this.ambNameEl.textContent = currentEnv ? currentEnv.name : "SEM AMBIENTE";
    this.ambCategoryEl.textContent = currentEnv
      ? CATEGORY_LABELS[currentEnv.category] || currentEnv.category.toUpperCase()
      : "—";

    const isMoodSilenced = !session.combat_mode && (session.mood_zone_id || "silence") === "silence";
    this.ambSilencedBadge?.classList.toggle("is-hidden", !isMoodSilenced);
    this.ambXfadeMeta?.classList.toggle("is-hidden", isMoodSilenced);

    const pct = Math.round((session.intensity ?? 0.75) * 200) / 2;
    if (document.activeElement !== this.intensitySlider) {
      this.intensitySlider.value = String(pct);
    }
    updateSliderTrack(this.intensitySlider);
    this.intensityVal.textContent = `${Math.round(pct)}%`;

    document.querySelectorAll("#variantControl .seg-btn").forEach((btn) => {
      const key = btn.dataset.variant;
      const available = Boolean(currentEnv && currentEnv.variants && currentEnv.variants[key]);
      btn.disabled = !available;
      btn.classList.toggle("is-active", available && session.variant_key === key);
    });

    this._renderElements(currentEnv, session.active_element_ids || []);
    this._renderLayers(session.active_layers || [], library.layers || []);
  }

  /** Renderiza os até 5 botões de elementos contextuais. @private */
  _renderElements(currentEnv, activeIds) {
    this.elementsGrid.innerHTML = "";
    const elements = currentEnv?.elements || [];
    if (elements.length === 0) {
      for (let i = 0; i < 5; i += 1) {
        const placeholder = document.createElement("button");
        placeholder.className = "elem-btn";
        placeholder.disabled = true;
        placeholder.textContent = "—";
        this.elementsGrid.appendChild(placeholder);
      }
      return;
    }

    const activeSet = new Set(activeIds);
    elements.slice(0, 5).forEach((elem) => {
      const isOn = activeSet.has(elem.id);
      const btn = document.createElement("button");
      btn.className = `elem-btn ${isOn ? "is-on" : ""}`;
      btn.disabled = !elem.available;
      btn.title = elem.available ? elem.name : `${elem.name} (asset ausente)`;
      btn.textContent = elem.available ? elem.name : `! ${elem.name}`;
      btn.addEventListener("click", async () => {
        if (this.store.state.audioLocked) {
          showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
          return;
        }
        const nextSet = new Set(this.store.state.session.active_element_ids || []);
        if (nextSet.has(elem.id)) nextSet.delete(elem.id);
        else nextSet.add(elem.id);
        const nextIds = [...nextSet];
        this.store.updateSession({ active_element_ids: nextIds });
        await this.engine.syncElements(currentEnv.id, nextIds);
        if (this.onDiscreteChange) this.onDiscreteChange();
      });
      this.elementsGrid.appendChild(btn);
    });
  }

  /** Renderiza os 4 slots fixos de camadas livres preservando sliders durante o arrasto (Issue #5). @private */
  _renderLayers(activeLayers, layerAssets) {
    const bySlot = new Map(activeLayers.map((item) => [item.slot, item]));
    const assetsById = new Map(layerAssets.map((a) => [a.id, a]));

    const structureKey = [
      layerAssets.length,
      ...[1, 2, 3, 4].map((slotNum) => {
        const cfg = bySlot.get(slotNum);
        return cfg ? `${slotNum}:${cfg.asset_id}:${Boolean(cfg.enabled)}` : `${slotNum}:empty`;
      }),
    ].join("|");

    const activeEl = document.activeElement;
    const draggingLayerSlider = Boolean(
      activeEl && this.layersGrid.contains(activeEl) && activeEl.matches('input[type="range"]')
    );

    if (draggingLayerSlider || structureKey === this._lastLayersStructureKey) {
      for (let slotNum = 1; slotNum <= 4; slotNum += 1) {
        const cfg = bySlot.get(slotNum);
        if (!cfg) continue;
        const slotEl = this.layersGrid.querySelector(`[data-layer-slot="${slotNum}"]`);
        const slider = slotEl?.querySelector('input[type="range"]');
        const label = slotEl?.querySelector("[data-layer-vol-label]");
        if (!slider) continue;
        const volPct = Math.round((cfg.volume ?? 0.7) * 200) / 2;
        if (document.activeElement !== slider) {
          slider.value = String(volPct);
        }
        updateSliderTrack(slider);
        if (label) label.textContent = `${Math.round(Number(slider.value))}%`;
      }
      if (!draggingLayerSlider) return;
      if (structureKey === this._lastLayersStructureKey) return;
    }

    this._lastLayersStructureKey = structureKey;
    this.layersGrid.innerHTML = "";

    for (let slotNum = 1; slotNum <= 4; slotNum += 1) {
      const slotCfg = bySlot.get(slotNum);
      if (!slotCfg) {
        const empty = document.createElement("button");
        empty.className = "layer-slot is-empty";
        empty.dataset.action = "open-layer-selector";
        empty.dataset.layerSlot = String(slotNum);
        empty.textContent = `+ ADICIONAR CAMADA (SLOT ${slotNum})`;
        empty.addEventListener("click", () => this.openLayerDrawer(slotNum));
        this.layersGrid.appendChild(empty);
        continue;
      }

      const asset = assetsById.get(slotCfg.asset_id);
      const title = asset?.title || slotCfg.asset_id;
      const volPct = Math.round((slotCfg.volume ?? 0.7) * 200) / 2;

      const row = document.createElement("div");
      row.className = "layer-slot";
      row.dataset.layerSlot = String(slotNum);
      row.innerHTML = `
        <button class="layer-toggle ${slotCfg.enabled ? "is-on" : ""}" data-action="toggle-layer">${slotCfg.enabled ? "ON" : "OFF"}</button>
        <span class="layer-name" title="${title}">${title}</span>
        <input class="layer-vol-slider" type="range" data-action="layer-volume" min="0" max="100" step="0.5" value="${volPct}" aria-label="Volume ${title}" />
        <span class="layer-vol-val tabular" data-layer-vol-label>${Math.round(volPct)}%</span>
        <button class="layer-remove" data-action="remove-layer" title="Remover camada">×</button>
      `;

      const sliderEl = row.querySelector("input");
      const volLabel = row.querySelector("[data-layer-vol-label]");
      updateSliderTrack(sliderEl);
      attachWheelFineTune(sliderEl);

      row.querySelector(".layer-toggle").addEventListener("click", async () => {
        const updated = (this.store.state.session.active_layers || []).map((item) =>
          item.slot === slotNum ? { ...item, enabled: !item.enabled } : item
        );
        this.store.updateSession({ active_layers: updated });
        await this.engine.syncLayers(updated);
        if (this.onDiscreteChange) this.onDiscreteChange();
      });

      sliderEl.addEventListener("input", async (e) => {
        const pctVal = Number(e.target.value);
        const nextVol = pctVal / 100;
        if (volLabel) volLabel.textContent = `${Math.round(pctVal)}%`;
        updateSliderTrack(sliderEl);
        const updated = (this.store.state.session.active_layers || []).map((item) =>
          item.slot === slotNum ? { ...item, volume: nextVol } : item
        );
        this.store.updateSession({ active_layers: updated });
        await this.engine.syncLayers(updated);
        if (this.onContinuousChange) this.onContinuousChange();
      });

      row.querySelector(".layer-remove").addEventListener("click", async () => {
        const updated = (this.store.state.session.active_layers || []).filter(
          (item) => item.slot !== slotNum
        );
        this.store.updateSession({ active_layers: updated });
        await this.engine.syncLayers(updated);
        if (this.onDiscreteChange) this.onDiscreteChange();
      });

      this.layersGrid.appendChild(row);
    }
  }

  /** Renderiza a lista do Drawer T2 (Catálogo de Ambientes). */
  renderCatalog() {
    const { library, session, ambCategoryFilter, ambSearchQuery } = this.store.state;
    const envs = library.environments || [];
    const q = (ambSearchQuery || "").trim().toLowerCase();

    const filtered = envs.filter((env) => {
      const matchCat =
        ambCategoryFilter === "all" ||
        (ambCategoryFilter === "fav" && env.is_favorite) ||
        env.category === ambCategoryFilter;
      const matchQ =
        !q ||
        env.name.toLowerCase().includes(q) ||
        (env.tags || []).some((t) => t.toLowerCase().includes(q));
      return matchCat && matchQ;
    });

    this.ambCatalogList.innerHTML = "";
    if (filtered.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Nenhum ambiente encontrado para este filtro.";
      this.ambCatalogList.appendChild(empty);
      return;
    }

    filtered.forEach((env) => {
      const row = document.createElement("div");
      row.className = `amb-option ${env.id === session.environment_id ? "is-selected" : ""}`;

      const info = document.createElement("div");
      const varKeys = Object.keys(env.variants || {}).join(" / ");
      info.innerHTML = `
        <div class="amb-option-title">${env.name}</div>
        <div class="module-meta">${CATEGORY_LABELS[env.category] || env.category} • Variantes: ${varKeys}</div>
      `;

      const actions = document.createElement("div");
      actions.className = "sfx-pad-meta";

      const favBtn = document.createElement("button");
      favBtn.className = `fav-star ${env.is_favorite ? "is-fav" : ""}`;
      favBtn.title = "Favoritar ambiente";
      favBtn.textContent = "★";
      favBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        try {
          await this.api.setFavorite("environment", env.id, !env.is_favorite);
          const nextEnvs = (this.store.state.library.environments || []).map((item) =>
            item.id === env.id ? { ...item, is_favorite: !env.is_favorite } : item
          );
          this.store.update({ library: { ...this.store.state.library, environments: nextEnvs } });
          this.renderCatalog();
        } catch (err) {
          showToast(err.message || "Falha ao atualizar favorito.", "warn");
        }
      });

      const badge = document.createElement("span");
      badge.className = "module-meta";
      badge.textContent = env.id === session.environment_id ? "ATIVO" : "SELECIONAR";

      actions.appendChild(favBtn);
      actions.appendChild(badge);
      row.appendChild(info);
      row.appendChild(actions);

      row.addEventListener("click", async () => {
        if (this.store.state.audioLocked) {
          showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
          return;
        }
        const preferredVar = env.variants?.[session.variant_key] ? session.variant_key : "normal";
        this.store.updateSession({
          environment_id: env.id,
          variant_key: preferredVar,
          active_element_ids: [],
        });
        this.ambDrawer.classList.remove("is-open");
        await this.engine.setEnvironment(env.id, preferredVar);
        await this.engine.syncElements(env.id, []);
        if (this.onDiscreteChange) this.onDiscreteChange();
        showToast(`Ambiente alterado para ${env.name}.`, "ok");
      });

      this.ambCatalogList.appendChild(row);
    });
  }

  /** Abre o Drawer T3 para escolher uma camada livre para o slot informado. */
  openLayerDrawer(slotNum) {
    this.store.update({ editingLayerSlot: slotNum });
    const layers = this.store.state.library.layers || [];
    this.layerCatalogList.innerHTML = "";

    if (layers.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "Nenhuma camada (type: layer) cadastrada no library.yaml.";
      this.layerCatalogList.appendChild(empty);
    } else {
      layers.forEach((layer) => {
        const btn = document.createElement("button");
        btn.className = "amb-option";
        btn.innerHTML = `<span>${layer.title}</span><span class="module-meta">+ SLOT ${slotNum}</span>`;
        btn.addEventListener("click", async () => {
          if (this.store.state.audioLocked) {
            showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
            return;
          }
          const others = (this.store.state.session.active_layers || []).filter(
            (item) => item.slot !== slotNum
          );
          const nextLayers = [
            ...others,
            { slot: slotNum, asset_id: layer.id, volume: 0.65, enabled: true },
          ].sort((a, b) => a.slot - b.slot);
          this.store.updateSession({ active_layers: nextLayers });
          this.layerDrawer.classList.remove("is-open");
          await this.engine.syncLayers(nextLayers);
          if (this.onDiscreteChange) this.onDiscreteChange();
        });
        this.layerCatalogList.appendChild(btn);
      });
    }

    this.ambDrawer.classList.remove("is-open");
    this.layerDrawer.classList.add("is-open");
  }
}
