/**
 * Módulo UI de Ambiente, Variantes, Intensidade, 5 Elementos e 4 Camadas Livres (Épico B).
 */
import { showConfirmDialog } from "./dialog.js";
import { attachWheelFineTune, updateSliderTrack } from "./slider-utils.js";
import { showToast } from "./toast.js";

const CATEGORY_LABELS = {
  ship: "NAVE",
  station: "ESTAÇÃO",
  surface: "SUPERFÍCIE",
  custom: "CUSTOM",
};

const VARIANT_LABELS = {
  normal: "Normal",
  emergency: "Emergência",
  no_power: "Sem Energia",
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
    this.ambBaseSelect = document.getElementById("ambBaseSelect");
    this.ambSilencedBadge = document.getElementById("ambSilencedBadge");
    this.ambXfadeMeta = document.getElementById("ambXfadeMeta");
    this.ambXfadeBar = document.getElementById("ambXfadeBar");
    this.elementsGrid = document.getElementById("elementsGrid");
    this.layersGrid = document.getElementById("layersGrid");
    this.intensitySlider = document.getElementById("intensitySlider");
    this.intensityVal = document.getElementById("intensityVal");
    this.ambDrawer = document.getElementById("ambCatalogDrawer");
    this.ambCatalogList = document.getElementById("ambCatalogList");
    this.ambSearchInput = document.getElementById("ambSearch");
    this.layerDrawer = document.getElementById("layerSelectorDrawer");
    this.layerCatalogList = document.getElementById("layerCatalogList");

    this.customEnvForm = document.getElementById("customEnvFormPanel");
    this.ceFormTitle = document.getElementById("ceFormTitle");
    this.ceNameInput = document.getElementById("ceName");
    this.ceCategorySelect = document.getElementById("ceCategory");
    this.ceVarNormal = document.getElementById("ceVarNormal");
    this.ceVarEmergency = document.getElementById("ceVarEmergency");
    this.ceVarNoPower = document.getElementById("ceVarNoPower");
    this.ceElementsList = document.getElementById("ceElementsList");
    this.btnNewCustomEnv = document.getElementById("btnNewCustomEnv");
    this.btnCancelCustomEnv = document.getElementById("btnCancelCustomEnv");

    /** @type {string | null} */
    this.editingCustomEnvId = null;
    /** @type {Map<string, string>} Overrides ao vivo por `${envId}:${variantKey}` */
    this.liveBaseOverrides = new Map();
    this._lastLayersStructureKey = "";
    this._lastBaseOptionsKey = "";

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

    this.ambBaseSelect?.addEventListener("change", async (e) => {
      const nextAssetId = e.target.value;
      if (!nextAssetId) return;
      await this._handleQuickBaseAssetChange(nextAssetId);
    });

    this.btnNewCustomEnv?.addEventListener("click", () => {
      this._openCustomEnvForm(null);
    });

    this.btnCancelCustomEnv?.addEventListener("click", () => {
      this._closeCustomEnvForm();
    });

    this.customEnvForm?.addEventListener("submit", async (e) => {
      e.preventDefault();
      await this._submitCustomEnvForm();
    });

    document.getElementById("btnOpenAmbCatalog").addEventListener("click", () => {
      this._closeCustomEnvForm();
      this.renderCatalog();
      this.ambDrawer.classList.add("is-open");
      this.layerDrawer.classList.remove("is-open");
    });

    document.getElementById("btnCloseAmbCatalog").addEventListener("click", () => {
      this._closeCustomEnvForm();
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

    this.engine.addEventListener("engine:crossfadeProgress", (e) => {
      const { channel, progress, active } = e.detail;
      if (channel !== "ambience" || !this.ambXfadeMeta) return;
      const pct = Math.round(progress * 100);
      if (active) {
        this.ambXfadeMeta.classList.remove("is-hidden");
        this.ambXfadeMeta.textContent = `XFADE ${pct}%`;
        if (this.ambXfadeBar) {
          this.ambXfadeBar.classList.add("is-running");
          this.ambXfadeBar.style.width = `${pct}%`;
        }
      } else {
        this.ambXfadeMeta.classList.add("is-hidden");
        if (this.ambXfadeBar) {
          this.ambXfadeBar.style.width = "100%";
          setTimeout(() => {
            this.ambXfadeBar.classList.remove("is-running");
            this.ambXfadeBar.style.width = "0%";
          }, 220);
        }
      }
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
    if (isMoodSilenced) {
      this.ambXfadeMeta?.classList.add("is-hidden");
    }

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

    this._renderBaseSelector(currentEnv, session.variant_key || "normal", library.assets || []);
    this._renderElements(currentEnv, session.active_element_ids || []);
    this._renderLayers(session.active_layers || [], library.layers || []);
  }

  /** Retorna assets elegíveis para Som Base (`ambience`, `variant` ou `layer`). @private */
  _getBaseCandidates(assets = []) {
    return assets.filter(
      (a) => a.available && (a.type === "ambience" || a.type === "variant" || a.type === "layer")
    );
  }

  /** Retorna assets elegíveis para Elementos Contextuais (`element` ou `layer`). @private */
  _getElementCandidates(assets = []) {
    return assets.filter((a) => a.available && (a.type === "element" || a.type === "layer"));
  }

  /** Popula o seletor compacto de Som Base no bloco Ambiente do Cockpit. @private */
  _renderBaseSelector(currentEnv, variantKey, assets) {
    if (!this.ambBaseSelect) return;
    const candidates = this._getBaseCandidates(assets);
    const optionsKey = candidates.map((a) => `${a.id}:${a.title}`).join("|");
    if (optionsKey !== this._lastBaseOptionsKey) {
      this._lastBaseOptionsKey = optionsKey;
      this.ambBaseSelect.innerHTML = "";

      const noneOpt = document.createElement("option");
      noneOpt.value = "";
      noneOpt.textContent = "— Nenhum —";
      this.ambBaseSelect.appendChild(noneOpt);

      const typeLabels = { ambience: "AMBIENTE", variant: "VARIANTE", layer: "CAMADA" };
      ["ambience", "variant", "layer"].forEach((assetType) => {
        const groupItems = candidates.filter((a) => a.type === assetType);
        if (groupItems.length === 0) return;
        const optGroup = document.createElement("optgroup");
        optGroup.label = typeLabels[assetType];
        groupItems.forEach((asset) => {
          const opt = document.createElement("option");
          opt.value = asset.id;
          opt.textContent = asset.title;
          optGroup.appendChild(opt);
        });
        this.ambBaseSelect.appendChild(optGroup);
      });
    }

    const overrideKey = currentEnv ? `${currentEnv.id}:${variantKey}` : "";
    const activeAssetId =
      (overrideKey && this.liveBaseOverrides.get(overrideKey)) ||
      currentEnv?.variants?.[variantKey] ||
      currentEnv?.variants?.normal ||
      "";
    this.ambBaseSelect.value = activeAssetId;
    this.ambBaseSelect.disabled = candidates.length === 0;
  }

  /** Troca o Som Base ao vivo com crossfade suave (persistindo se `is_custom`). @private */
  async _handleQuickBaseAssetChange(assetId) {
    if (this.store.state.audioLocked) {
      showToast("Áudio bloqueado — clique em INICIAR SESSÃO para destravar.", "warn");
      this.render();
      return;
    }

    const { session, library } = this.store.state;
    const currentEnv = (library.environments || []).find((e) => e.id === session.environment_id);
    const variantKey = session.variant_key || "normal";

    if (currentEnv && currentEnv.is_custom) {
      try {
        const updated = await this.api.updateEnvironment(currentEnv.id, {
          name: currentEnv.name,
          category: currentEnv.category,
          icon: currentEnv.icon || null,
          tags: currentEnv.tags || [],
          variants: { ...(currentEnv.variants || {}), [variantKey]: assetId },
          elements: (currentEnv.elements || []).map((el) => ({
            id: el.id,
            name: el.name,
            icon: el.icon || null,
            asset_id: el.asset_id,
            default_gain: el.default_gain ?? 0.7,
          })),
        });
        this._syncEnvironmentList(
          (library.environments || []).map((item) => (item.id === updated.id ? updated : item))
        );
        await this.engine.setBaseAsset(assetId);
        showToast(`Som base de "${updated.name}" salvo.`, "ok");
      } catch (err) {
        showToast(err.message || "Falha ao salvar som base.", "warn");
      }
      return;
    }

    if (currentEnv) {
      this.liveBaseOverrides.set(`${currentEnv.id}:${variantKey}`, assetId);
    }
    await this.engine.setBaseAsset(assetId);
    const chosen = (library.assets || []).find((a) => a.id === assetId);
    showToast(`Som base trocado ao vivo: ${chosen?.title || assetId}.`, "ok");
  }

  /** Sincroniza `library.environments` no Store e no `AmbienceMixerController`. @private */
  _syncEnvironmentList(nextEnvs) {
    const nextLibrary = { ...this.store.state.library, environments: nextEnvs };
    this.store.update({ library: nextLibrary });
    this.engine.ambienceController?.setLibrary(nextLibrary);
  }

  /** Popula selects de Som Base/variantes no formulário de ambiente personalizado. @private */
  _populateVariantSelect(selectEl, candidates, selectedId, allowEmpty) {
    if (!selectEl) return;
    selectEl.innerHTML = "";
    if (allowEmpty) {
      const empty = document.createElement("option");
      empty.value = "";
      empty.textContent = "— Nenhuma —";
      selectEl.appendChild(empty);
    }
    candidates.forEach((asset) => {
      const opt = document.createElement("option");
      opt.value = asset.id;
      opt.textContent = `${asset.title} (${asset.type})`;
      selectEl.appendChild(opt);
    });
    selectEl.value = selectedId || (allowEmpty ? "" : candidates[0]?.id || "");
  }

  /** Abre o formulário inline de criação ou edição de ambiente personalizado. @private */
  _openCustomEnvForm(env) {
    if (!this.customEnvForm) return;
    const assets = this.store.state.library.assets || [];
    const baseCandidates = this._getBaseCandidates(assets);
    const elemCandidates = this._getElementCandidates(assets);

    this.editingCustomEnvId = env ? env.id : null;
    this.ceFormTitle.textContent = env
      ? `EDITAR: ${env.name.toUpperCase()}`
      : "CRIAR AMBIENTE PERSONALIZADO";
    this.ceNameInput.value = env ? env.name : "";
    this.ceCategorySelect.value = env ? env.category : "custom";

    this._populateVariantSelect(this.ceVarNormal, baseCandidates, env?.variants?.normal, false);
    this._populateVariantSelect(
      this.ceVarEmergency,
      baseCandidates,
      env?.variants?.emergency,
      true
    );
    this._populateVariantSelect(this.ceVarNoPower, baseCandidates, env?.variants?.no_power, true);

    this.ceElementsList.innerHTML = "";
    for (let i = 0; i < 5; i += 1) {
      const existing = env?.elements?.[i] || null;
      const row = document.createElement("div");
      row.className = "ce-elem-row";

      const assetSel = document.createElement("select");
      assetSel.className = "field-input";
      assetSel.dataset.ceElemAsset = String(i);
      assetSel.setAttribute("aria-label", `Asset do elemento ${i + 1}`);
      this._populateVariantSelect(assetSel, elemCandidates, existing?.asset_id, true);

      const nameInp = document.createElement("input");
      nameInp.type = "text";
      nameInp.className = "field-input";
      nameInp.dataset.ceElemName = String(i);
      nameInp.maxLength = 60;
      nameInp.placeholder = `Nome elem. ${i + 1} (opc.)`;
      nameInp.value = existing?.name || "";

      row.append(assetSel, nameInp);
      this.ceElementsList.appendChild(row);
    }

    this.customEnvForm.classList.remove("is-hidden");
    this.ceNameInput.focus();
  }

  /** Fecha e limpa o estado de edição do formulário de ambiente personalizado. @private */
  _closeCustomEnvForm() {
    this.customEnvForm?.classList.add("is-hidden");
    this.editingCustomEnvId = null;
  }

  /** Persiste criação ou edição de ambiente personalizado via API REST. @private */
  async _submitCustomEnvForm() {
    const name = (this.ceNameInput.value || "").trim();
    const normalAsset = this.ceVarNormal.value;
    if (!name || !normalAsset) {
      showToast("Informe o nome e o Som Base (normal).", "warn");
      return;
    }

    const variants = { normal: normalAsset };
    if (this.ceVarEmergency.value) variants.emergency = this.ceVarEmergency.value;
    if (this.ceVarNoPower.value) variants.no_power = this.ceVarNoPower.value;

    const assetsById = new Map((this.store.state.library.assets || []).map((a) => [a.id, a]));
    const elements = [];
    for (let i = 0; i < 5; i += 1) {
      const assetSel = this.ceElementsList.querySelector(`[data-ce-elem-asset="${i}"]`);
      const nameInp = this.ceElementsList.querySelector(`[data-ce-elem-name="${i}"]`);
      const assetId = assetSel?.value || "";
      if (!assetId) continue;
      const fallbackName = assetsById.get(assetId)?.title || assetId;
      elements.push({
        name: (nameInp?.value || "").trim() || fallbackName.slice(0, 60),
        asset_id: assetId,
        default_gain: 0.65,
      });
    }

    const payload = {
      name,
      category: this.ceCategorySelect.value || "custom",
      variants,
      elements,
    };

    try {
      const currentEnvs = this.store.state.library.environments || [];
      if (this.editingCustomEnvId) {
        const updated = await this.api.updateEnvironment(this.editingCustomEnvId, payload);
        this._syncEnvironmentList(
          currentEnvs.map((item) => (item.id === updated.id ? updated : item))
        );
        showToast(`Ambiente "${updated.name}" atualizado.`, "ok");
      } else {
        const created = await this.api.createEnvironment(payload);
        this._syncEnvironmentList([...currentEnvs, created]);
        showToast(`Ambiente "${created.name}" criado.`, "ok");
      }
      this._closeCustomEnvForm();
      this.renderCatalog();
    } catch (err) {
      showToast(err.message || "Falha ao salvar ambiente personalizado.", "warn");
    }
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
      const varKeys = Object.keys(env.variants || {})
        .map((key) => VARIANT_LABELS[key] || key)
        .join(" / ");
      const titleRow = document.createElement("div");
      titleRow.className = "amb-option-title";
      titleRow.textContent = env.name;
      if (env.is_custom) {
        const customBadge = document.createElement("span");
        customBadge.className = "amb-custom-badge";
        customBadge.textContent = "CUSTOM";
        titleRow.appendChild(customBadge);
      }
      const metaRow = document.createElement("div");
      metaRow.className = "module-meta";
      metaRow.textContent = `${CATEGORY_LABELS[env.category] || env.category} • Variantes: ${varKeys}`;
      info.append(titleRow, metaRow);

      const actions = document.createElement("div");
      actions.className = "sfx-pad-meta";

      if (env.is_custom) {
        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "btn btn--sm";
        editBtn.title = `Editar ${env.name}`;
        editBtn.textContent = "EDITAR";
        editBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          this._openCustomEnvForm(env);
        });

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn--sm btn--danger";
        delBtn.title = `Excluir ${env.name}`;
        delBtn.textContent = "×";
        delBtn.addEventListener("click", async (e) => {
          e.stopPropagation();
          const confirmed = await showConfirmDialog({
            title: "EXCLUIR AMBIENTE",
            message: `Excluir o ambiente personalizado "${env.name}"?`,
            confirmLabel: "EXCLUIR",
          });
          if (!confirmed) return;
          try {
            await this.api.deleteEnvironment(env.id);
            const remaining = (this.store.state.library.environments || []).filter(
              (item) => item.id !== env.id
            );
            this._syncEnvironmentList(remaining);
            if (this.store.state.session.environment_id === env.id) {
              const fallbackId = remaining[0]?.id || null;
              this.store.updateSession({
                environment_id: fallbackId,
                variant_key: "normal",
                active_element_ids: [],
              });
              await this.engine.setEnvironment(fallbackId, "normal");
              await this.engine.syncElements(fallbackId, []);
              if (this.onDiscreteChange) this.onDiscreteChange();
            }
            this.renderCatalog();
            showToast(`Ambiente "${env.name}" removido.`, "ok");
          } catch (err) {
            showToast(err.message || "Falha ao excluir ambiente.", "warn");
          }
        });

        actions.append(editBtn, delBtn);
      }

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
        this.liveBaseOverrides.delete(`${env.id}:${preferredVar}`);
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
