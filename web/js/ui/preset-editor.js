/**
 * Módulo UI do Editor de Presets em Silêncio (Blind Edit — Issue #10).
 *
 * Isolado do AudioEngine: abrir, editar, cancelar ou salvar sem disparo
 * nunca altera o áudio ao vivo nem muta o estado da sessão ativa.
 */
import { attachWheelFineTune, updateSliderTrack } from "./slider-utils.js";
import { showToast } from "./toast.js";

const DEFAULT_ZONE_LABELS = {
  routine: "Rotina",
  mystery: "Mistério",
  hunt: "Caçada",
  panic: "Pânico",
  horror: "Horror",
  tragedy: "Tragédia",
  isolation: "Isolamento",
  paranoia: "Paranoia",
  silence: "Silêncio",
};

const ZONE_ORDER = [
  "routine",
  "mystery",
  "hunt",
  "panic",
  "horror",
  "tragedy",
  "isolation",
  "paranoia",
  "silence",
];

/**
 * Controlador do Drawer Editor de Presets em Silêncio.
 */
export class PresetEditorUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   api: import("../api-client.js").ApiClient,
   *   onSaveAndPlay?: (preset: object) => Promise<void>
   * }} deps
   */
  constructor({ store, api, onSaveAndPlay }) {
    this.store = store;
    this.api = api;
    this.onSaveAndPlay = onSaveAndPlay;

    this.drawer = document.getElementById("presetEditorDrawer");
    this.titleEl = document.getElementById("peDrawerTitle");
    this.liveStatusEl = document.getElementById("peLiveStatus");
    this.nameInput = document.getElementById("peName");
    this.objectiveInput = document.getElementById("peObjective");
    this.threatInput = document.getElementById("peThreat");
    this.moodGrid = document.getElementById("peMoodGrid");
    this.combatCheckbox = document.getElementById("peCombatMode");
    this.envSelect = document.getElementById("peEnvironment");
    this.variantGroup = document.getElementById("peVariantGroup");
    this.intensitySlider = document.getElementById("peIntensity");
    this.intensityVal = document.getElementById("peIntensityVal");
    this.elementsGrid = document.getElementById("peElementsGrid");
    this.layersList = document.getElementById("peLayersList");
    this.stingerSelect = document.getElementById("peStinger");

    this.volSliders = {
      master: {
        input: document.getElementById("peVolMaster"),
        label: document.getElementById("peVolMasterVal"),
      },
      music: {
        input: document.getElementById("peVolMusic"),
        label: document.getElementById("peVolMusicVal"),
      },
      ambience: {
        input: document.getElementById("peVolAmbience"),
        label: document.getElementById("peVolAmbienceVal"),
      },
      sfx: {
        input: document.getElementById("peVolSfx"),
        label: document.getElementById("peVolSfxVal"),
      },
    };

    this.btnSave = document.getElementById("btnPeSave");
    this.btnSavePlay = document.getElementById("btnPeSavePlay");
    this.btnCancel = document.getElementById("btnPeCancel");
    this.btnClose = document.getElementById("btnClosePresetEditor");

    /** @type {"create" | "edit"} */
    this.mode = "create";
    /** @type {string | null} */
    this.editingPresetId = null;
    /** @type {object | null} */
    this.draft = null;
    this._isSaving = false;

    this._bindEvents();
  }

  /** Registra ouvintes estáticos do editor sem acoplar áudio ao vivo. @private */
  _bindEvents() {
    this.btnClose?.addEventListener("click", () => this.close());
    this.btnCancel?.addEventListener("click", () => this.close());
    this.btnSave?.addEventListener("click", () => this.save(false));
    this.btnSavePlay?.addEventListener("click", () => this.save(true));

    this.nameInput?.addEventListener("input", (e) => {
      if (this.draft) this.draft.name = e.target.value;
    });

    this.objectiveInput?.addEventListener("input", (e) => {
      if (this.draft) this.draft.scene_objective = e.target.value;
    });

    this.threatInput?.addEventListener("input", (e) => {
      if (this.draft) this.draft.scene_threat_clock = e.target.value;
    });

    this.combatCheckbox?.addEventListener("change", (e) => {
      if (this.draft) this.draft.combat_mode = Boolean(e.target.checked);
    });

    this.envSelect?.addEventListener("change", (e) => {
      if (!this.draft) return;
      const nextEnvId = e.target.value || null;
      this.draft.environment_id = nextEnvId;
      this.draft.active_element_ids = [];
      this.draft.variant_key = this._resolveValidVariant(nextEnvId, this.draft.variant_key);
      this._renderEnvironmentSection();
    });

    this.variantGroup?.querySelectorAll("[data-pe-variant]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!this.draft || btn.disabled) return;
        this.draft.variant_key = btn.dataset.peVariant;
        this._renderVariantButtons();
      });
    });

    if (this.intensitySlider) {
      attachWheelFineTune(this.intensitySlider);
      this.intensitySlider.addEventListener("input", (e) => {
        if (!this.draft) return;
        const pct = Number(e.target.value);
        this.draft.intensity = Math.max(0, Math.min(1, pct / 100));
        this.intensityVal.textContent = `${Math.round(pct)}%`;
        updateSliderTrack(this.intensitySlider);
      });
    }

    Object.entries(this.volSliders).forEach(([channel, pair]) => {
      if (!pair.input) return;
      attachWheelFineTune(pair.input);
      pair.input.addEventListener("input", (e) => {
        if (!this.draft) return;
        const pct = Number(e.target.value);
        this.draft.volumes[channel] = Math.max(0, Math.min(1, pct / 100));
        pair.label.textContent = `${Math.round(pct)}%`;
        updateSliderTrack(pair.input);
      });
    });

    this.stingerSelect?.addEventListener("change", (e) => {
      if (this.draft) this.draft.stinger_asset_id = e.target.value || null;
    });

    this.store.addEventListener("state:changed", () => {
      if (this.drawer?.classList.contains("is-open")) {
        this._renderLiveStatus();
      }
    });
  }

  /** Abre o editor em silêncio para preparar um novo preset. */
  openForCreate() {
    const { session, presets } = this.store.state;
    const idxLabel = String(presets.length + 1).padStart(2, "0");
    this.mode = "create";
    this.editingPresetId = null;
    this.draft = this._buildDraftFromState(session, `${idxLabel}. NOVA CENA`, true);
    this._openDrawer("PREPARAR NOVO PRESET");
  }

  /**
   * Abre o editor em silêncio para editar qualquer preset (ativo ou inativo).
   * @param {string} presetId
   */
  openForEdit(presetId) {
    const preset = this.store.state.presets.find((p) => p.id === presetId);
    if (!preset) return;
    this.mode = "edit";
    this.editingPresetId = preset.id;
    this.draft = this._buildDraftFromState(preset, preset.name, false);
    this._openDrawer(`EDITAR: ${preset.name}`);
  }

  /** Fecha o drawer descartando alterações não salvas sem tocar no áudio. */
  close() {
    this.drawer?.classList.remove("is-open");
    this.draft = null;
    this.editingPresetId = null;
  }

  /** Constrói rascunho isolado sem referências compartilhadas com a sessão viva. @private */
  _buildDraftFromState(source, defaultName, isNew) {
    const fallbackVol = this.store.state.session.volumes || {
      master: 0.85,
      music: 0.75,
      ambience: 0.8,
      sfx: 0.9,
    };
    const volumes = source.volumes || fallbackVol;
    const envId = source.environment_id || null;
    return {
      campaign_id: source.campaign_id ?? this.store.state.session.active_campaign_id ?? null,
      name: defaultName,
      mood_zone_id: source.mood_zone_id || "silence",
      combat_mode: Boolean(source.combat_mode),
      environment_id: envId,
      variant_key: this._resolveValidVariant(envId, source.variant_key || "normal"),
      intensity: typeof source.intensity === "number" ? source.intensity : 0.75,
      active_element_ids: [...(source.active_element_ids || [])],
      active_layers: (source.active_layers || []).map((layer) => ({
        slot: Number(layer.slot),
        asset_id: layer.asset_id,
        volume: typeof layer.volume === "number" ? layer.volume : 0.65,
        enabled: layer.enabled !== false,
      })),
      volumes: {
        master: typeof volumes.master === "number" ? volumes.master : 0.85,
        music: typeof volumes.music === "number" ? volumes.music : 0.75,
        ambience: typeof volumes.ambience === "number" ? volumes.ambience : 0.8,
        sfx: typeof volumes.sfx === "number" ? volumes.sfx : 0.9,
      },
      stinger_asset_id: source.stinger_asset_id || null,
      scene_objective: isNew ? "" : source.scene_objective || "",
      scene_threat_clock: isNew ? "" : source.scene_threat_clock || "",
    };
  }

  /** Garante que a variante escolhida exista no ambiente selecionado. @private */
  _resolveValidVariant(environmentId, requestedVariant) {
    if (!environmentId) return "normal";
    const env = (this.store.state.library.environments || []).find((e) => e.id === environmentId);
    if (!env || !env.variants) return "normal";
    if (requestedVariant && env.variants[requestedVariant]) return requestedVariant;
    if (env.variants.normal) return "normal";
    const keys = Object.keys(env.variants);
    return keys[0] || "normal";
  }

  /** Abre o drawer fechando drawers concorrentes e renderiza o rascunho. @private */
  _openDrawer(headingText) {
    document.getElementById("ambCatalogDrawer")?.classList.remove("is-open");
    document.getElementById("layerSelectorDrawer")?.classList.remove("is-open");
    document.getElementById("presetActionsPopover")?.classList.remove("is-open");

    if (this.titleEl) this.titleEl.textContent = headingText;
    this._renderAll();
    this.drawer?.classList.add("is-open");
    this.nameInput?.focus();
    this.nameInput?.select();
  }

  /** Renderiza todas as seções do rascunho isolado. @private */
  _renderAll() {
    if (!this.draft) return;
    this._renderLiveStatus();

    this.nameInput.value = this.draft.name || "";
    this.objectiveInput.value = this.draft.scene_objective || "";
    this.threatInput.value = this.draft.scene_threat_clock || "";
    this.combatCheckbox.checked = Boolean(this.draft.combat_mode);

    this._renderMoodGrid();
    this._renderEnvironmentSelect();
    this._renderEnvironmentSection();
    this._renderLayers();
    this._renderVolumesAndStinger();
  }

  /** Atualiza o indicador do que está tocando ao vivo no momento. @private */
  _renderLiveStatus() {
    if (!this.liveStatusEl) return;
    const { session, presets, library } = this.store.state;
    const activePreset = presets.find((p) => p.id === session.active_preset_id);
    const zoneLabel = this._resolveZoneLabel(session.mood_zone_id).toUpperCase();
    const combatTag = session.combat_mode ? " + COMBATE" : "";
    const label = activePreset
      ? `AO VIVO: ${activePreset.name} (${zoneLabel}${combatTag})`
      : `AO VIVO: ${zoneLabel}${combatTag}`;
    this.liveStatusEl.textContent = label;
    this.liveStatusEl.title = library?.zones ? label : label;
  }

  /** Obtém o rótulo PT-BR de uma zona de mood. @private */
  _resolveZoneLabel(zoneId) {
    const zones = this.store.state.library?.zones || [];
    const found = zones.find((z) => z.id === zoneId);
    return found?.name || DEFAULT_ZONE_LABELS[zoneId] || zoneId || "Silêncio";
  }

  /** Renderiza os botões das 9 zonas de mood no rascunho. @private */
  _renderMoodGrid() {
    if (!this.moodGrid || !this.draft) return;
    this.moodGrid.innerHTML = "";
    ZONE_ORDER.forEach((zoneId) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `editor-mood-btn ${this.draft.mood_zone_id === zoneId ? "is-selected" : ""}`;
      btn.dataset.peMood = zoneId;
      btn.textContent = this._resolveZoneLabel(zoneId).toUpperCase();
      btn.addEventListener("click", () => {
        if (!this.draft) return;
        this.draft.mood_zone_id = zoneId;
        this._renderMoodGrid();
      });
      this.moodGrid.appendChild(btn);
    });
  }

  /** Popula o select de ambientes disponíveis na biblioteca. @private */
  _renderEnvironmentSelect() {
    if (!this.envSelect || !this.draft) return;
    const envs = this.store.state.library?.environments || [];
    this.envSelect.innerHTML = "";

    const noneOpt = document.createElement("option");
    noneOpt.value = "";
    noneOpt.textContent = "— SEM AMBIENTE —";
    this.envSelect.appendChild(noneOpt);

    envs.forEach((env) => {
      const opt = document.createElement("option");
      opt.value = env.id;
      opt.textContent = env.name;
      this.envSelect.appendChild(opt);
    });

    this.envSelect.value = this.draft.environment_id || "";
  }

  /** Atualiza variantes, slider de intensidade e elementos do ambiente no rascunho. @private */
  _renderEnvironmentSection() {
    this._renderVariantButtons();

    if (this.intensitySlider && this.draft) {
      const pct = Math.round((this.draft.intensity ?? 0.75) * 200) / 2;
      this.intensitySlider.value = String(pct);
      this.intensityVal.textContent = `${Math.round(pct)}%`;
      updateSliderTrack(this.intensitySlider);
    }

    this._renderElementsGrid();
  }

  /** Atualiza o estado habilitado/ativo dos botões de variante do ambiente. @private */
  _renderVariantButtons() {
    if (!this.variantGroup || !this.draft) return;
    const envs = this.store.state.library?.environments || [];
    const env = envs.find((e) => e.id === this.draft.environment_id) || null;
    this.variantGroup.querySelectorAll("[data-pe-variant]").forEach((btn) => {
      const key = btn.dataset.peVariant;
      const available = Boolean(env && env.variants && env.variants[key]);
      btn.disabled = !available;
      btn.classList.toggle("is-active", available && this.draft.variant_key === key);
    });
  }

  /** Renderiza os até 5 toggles de elementos contextuais do ambiente selecionado. @private */
  _renderElementsGrid() {
    if (!this.elementsGrid || !this.draft) return;
    this.elementsGrid.innerHTML = "";
    const envs = this.store.state.library?.environments || [];
    const env = envs.find((e) => e.id === this.draft.environment_id) || null;
    const elements = env?.elements || [];

    if (elements.length === 0) {
      const hint = document.createElement("span");
      hint.className = "preset-empty-hint";
      hint.textContent = env
        ? "Ambiente sem elementos contextuais."
        : "Selecione um ambiente para configurar elementos.";
      this.elementsGrid.appendChild(hint);
      return;
    }

    const activeSet = new Set(this.draft.active_element_ids || []);
    elements.slice(0, 5).forEach((elem) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const isOn = activeSet.has(elem.id);
      btn.className = `elem-btn ${isOn ? "is-on" : ""}`;
      btn.disabled = !elem.available;
      btn.textContent = elem.available ? elem.name : `! ${elem.name}`;
      btn.addEventListener("click", () => {
        if (!this.draft || !elem.available) return;
        const current = new Set(this.draft.active_element_ids || []);
        if (current.has(elem.id)) current.delete(elem.id);
        else current.add(elem.id);
        this.draft.active_element_ids = [...current];
        this._renderElementsGrid();
      });
      this.elementsGrid.appendChild(btn);
    });
  }

  /** Renderiza os 4 slots configuráveis de camadas livres no rascunho. @private */
  _renderLayers() {
    if (!this.layersList || !this.draft) return;
    const availableLayers = this.store.state.library?.layers || [];
    this.layersList.innerHTML = "";

    for (let slotNum = 1; slotNum <= 4; slotNum += 1) {
      const existing = this.draft.active_layers.find((l) => l.slot === slotNum) || null;
      const row = document.createElement("div");
      row.className = "editor-layer-row";

      const slotLabel = document.createElement("span");
      slotLabel.className = "editor-layer-slot";
      slotLabel.textContent = `SLOT ${slotNum}`;

      const select = document.createElement("select");
      select.className = "field-input";
      select.setAttribute("aria-label", `Camada do slot ${slotNum}`);
      const emptyOpt = document.createElement("option");
      emptyOpt.value = "";
      emptyOpt.textContent = "— Vazio —";
      select.appendChild(emptyOpt);

      availableLayers.forEach((layerAsset) => {
        const opt = document.createElement("option");
        opt.value = layerAsset.id;
        opt.textContent = layerAsset.title;
        select.appendChild(opt);
      });
      select.value = existing?.asset_id || "";

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      const isEnabled = existing ? existing.enabled !== false : true;
      toggleBtn.className = `layer-toggle ${existing && isEnabled ? "is-on" : ""}`;
      toggleBtn.textContent = existing ? (isEnabled ? "ON" : "OFF") : "—";
      toggleBtn.disabled = !existing;

      const volSlider = document.createElement("input");
      volSlider.type = "range";
      volSlider.min = "0";
      volSlider.max = "100";
      volSlider.step = "1";
      const volPct = existing ? Math.round((existing.volume ?? 0.65) * 100) : 65;
      volSlider.value = String(volPct);
      volSlider.disabled = !existing;
      volSlider.setAttribute("aria-label", `Volume da camada ${slotNum}`);
      attachWheelFineTune(volSlider);
      updateSliderTrack(volSlider);

      const volVal = document.createElement("span");
      volVal.className = "layer-vol-val tabular";
      volVal.textContent = existing ? `${volPct}%` : "—";

      select.addEventListener("change", (e) => {
        if (!this.draft) return;
        const assetId = e.target.value;
        const others = this.draft.active_layers.filter((l) => l.slot !== slotNum);
        if (!assetId) {
          this.draft.active_layers = others;
        } else {
          const prev = this.draft.active_layers.find((l) => l.slot === slotNum);
          this.draft.active_layers = [
            ...others,
            {
              slot: slotNum,
              asset_id: assetId,
              volume: prev ? prev.volume : 0.65,
              enabled: prev ? prev.enabled : true,
            },
          ].sort((a, b) => a.slot - b.slot);
        }
        this._renderLayers();
      });

      toggleBtn.addEventListener("click", () => {
        if (!this.draft) return;
        this.draft.active_layers = this.draft.active_layers.map((l) =>
          l.slot === slotNum ? { ...l, enabled: !l.enabled } : l
        );
        this._renderLayers();
      });

      volSlider.addEventListener("input", (e) => {
        if (!this.draft) return;
        const pct = Number(e.target.value);
        volVal.textContent = `${Math.round(pct)}%`;
        updateSliderTrack(volSlider);
        this.draft.active_layers = this.draft.active_layers.map((l) =>
          l.slot === slotNum ? { ...l, volume: Math.max(0, Math.min(1, pct / 100)) } : l
        );
      });

      row.append(slotLabel, select, toggleBtn, volSlider, volVal);
      this.layersList.appendChild(row);
    }
  }

  /** Renderiza os volumes por canal e o seletor de stinger do rascunho. @private */
  _renderVolumesAndStinger() {
    if (!this.draft) return;
    Object.entries(this.volSliders).forEach(([channel, pair]) => {
      if (!pair.input) return;
      const pct = Math.round((this.draft.volumes[channel] ?? 0.85) * 100);
      pair.input.value = String(pct);
      pair.label.textContent = `${pct}%`;
      updateSliderTrack(pair.input);
    });

    if (this.stingerSelect) {
      const stingers = this.store.state.library?.stingers || [];
      this.stingerSelect.innerHTML = "";

      const noneOpt = document.createElement("option");
      noneOpt.value = "";
      noneOpt.textContent = "— Padrão da Biblioteca —";
      this.stingerSelect.appendChild(noneOpt);

      stingers.forEach((st) => {
        const opt = document.createElement("option");
        opt.value = st.id;
        opt.textContent = st.title;
        this.stingerSelect.appendChild(opt);
      });
      this.stingerSelect.value = this.draft.stinger_asset_id || "";
    }
  }

  /**
   * Persiste o preset no backend; quando `playNow` é true, aplica o som imediatamente.
   * @param {boolean} playNow
   */
  async save(playNow) {
    if (!this.draft || this._isSaving) return;
    const cleanName = (this.draft.name || "").trim();
    if (!cleanName) {
      showToast("Informe um nome para o preset.", "warn");
      this.nameInput?.focus();
      return;
    }

    const payload = {
      ...this.draft,
      name: cleanName,
      active_layers: [...this.draft.active_layers].sort((a, b) => a.slot - b.slot),
    };

    this._setSavingState(true);
    try {
      let saved;
      if (this.mode === "edit" && this.editingPresetId) {
        saved = await this.api.updatePreset(this.editingPresetId, payload);
        const nextPresets = this.store.state.presets.map((p) =>
          p.id === saved.id ? saved : p
        );
        this.store.update({ presets: nextPresets });
      } else {
        saved = await this.api.createPreset(payload);
        this.store.update({ presets: [...this.store.state.presets, saved] });
      }

      this.close();

      if (playNow) {
        if (this.onSaveAndPlay) {
          await this.onSaveAndPlay(saved);
        }
        showToast(`Preset "${saved.name}" salvo e iniciado.`, "ok");
      } else {
        const isDirty = this.store.computePresetModified(this.store.state.session);
        if (isDirty !== Boolean(this.store.state.session.is_preset_modified)) {
          this.store.updateSession({ is_preset_modified: isDirty });
        }
        showToast(`Preset "${saved.name}" salvo em silêncio.`, "ok");
      }
    } catch (err) {
      showToast(err.message || "Falha ao salvar preset.", "warn");
    } finally {
      this._setSavingState(false);
    }
  }

  /** Desabilita botões de ação enquanto a requisição está em curso. @private */
  _setSavingState(saving) {
    this._isSaving = saving;
    if (this.btnSave) this.btnSave.disabled = saving;
    if (this.btnSavePlay) this.btnSavePlay.disabled = saving;
    if (this.btnCancel) this.btnCancel.disabled = saving;
  }
}
