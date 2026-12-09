/**
 * Módulo UI de Presets de Cena (Abas no topo, marcador ● modificado, aplicar em 1 clique — D5).
 */
import { showToast } from "./toast.js";

/**
 * Controlador da barra de Presets de Cena.
 */
export class PresetsUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   engine: import("../audio-engine/index.js").AudioEngine,
   *   api: import("../api-client.js").ApiClient,
   *   onPresetApplied?: (preset: object) => Promise<void>
   * }} deps
   */
  constructor({ store, engine, api, onPresetApplied }) {
    this.store = store;
    this.engine = engine;
    this.api = api;
    this.onPresetApplied = onPresetApplied;

    this.tabsContainer = document.getElementById("presetsTabs");
    this.btnUpdatePreset = document.getElementById("btnUpdatePreset");
    this.btnNewPreset = document.getElementById("btnNewPreset");
    this.btnPresetActions = document.getElementById("btnPresetActions");
    this.actionsPopover = document.getElementById("presetActionsPopover");
    this.confirmModal = document.getElementById("confirmPresetModal");
    this.confirmText = document.getElementById("confirmPresetText");

    this._bindEvents();
  }

  /** Registra ações de criar, atualizar, renomear, duplicar, reordenar e excluir presets. @private */
  _bindEvents() {
    this.btnNewPreset.addEventListener("click", () => this.createFromCurrent());

    this.btnUpdatePreset.addEventListener("click", () => {
      const preset = this._getActivePreset();
      if (!preset) return;
      this.confirmText.textContent = `Sobrescrever "${preset.name}" com o estado atual de Mood, Ambiente e Volumes?`;
      this.confirmModal.classList.add("is-open");
    });

    document.getElementById("btnConfirmPresetSave").addEventListener("click", async () => {
      const preset = this._getActivePreset();
      this.confirmModal.classList.remove("is-open");
      if (!preset) return;
      await this.overwritePreset(preset.id);
    });

    this.btnPresetActions.addEventListener("click", () => {
      if (!this._getActivePreset()) {
        showToast("Selecione ou crie um preset primeiro.", "info");
        return;
      }
      this.actionsPopover.classList.toggle("is-open");
    });

    this.actionsPopover.querySelector('[data-action="close-overlay"]')?.addEventListener("click", () => {
      this.actionsPopover.classList.remove("is-open");
    });

    this.actionsPopover.querySelector('[data-action="preset-rename"]')?.addEventListener("click", () => {
      this.actionsPopover.classList.remove("is-open");
      this.renameActivePreset();
    });

    this.actionsPopover
      .querySelector('[data-action="preset-duplicate"]')
      ?.addEventListener("click", () => {
        this.actionsPopover.classList.remove("is-open");
        this.duplicateActivePreset();
      });

    this.actionsPopover
      .querySelector('[data-action="preset-move-left"]')
      ?.addEventListener("click", () => {
        this.actionsPopover.classList.remove("is-open");
        this.moveActivePreset(-1);
      });

    this.actionsPopover
      .querySelector('[data-action="preset-move-right"]')
      ?.addEventListener("click", () => {
        this.actionsPopover.classList.remove("is-open");
        this.moveActivePreset(1);
      });

    this.actionsPopover.querySelector('[data-action="preset-delete"]')?.addEventListener("click", () => {
      this.actionsPopover.classList.remove("is-open");
      this.deleteActivePreset();
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Retorna o preset ativo no store. @private */
  _getActivePreset() {
    const id = this.store.state.session.active_preset_id;
    return this.store.state.presets.find((p) => p.id === id) || null;
  }

  /** Aplica um preset de cena em 1 clique sem modal bloqueante (D5 / <= 4 s). */
  async applyPreset(presetId) {
    const preset = this.store.state.presets.find((p) => p.id === presetId);
    if (!preset) return;

    const patch = {
      active_preset_id: preset.id,
      is_preset_modified: false,
      mood_zone_id: preset.mood_zone_id,
      previous_mood_zone_id: preset.mood_zone_id,
      combat_mode: Boolean(preset.combat_mode),
      environment_id: preset.environment_id || null,
      variant_key: preset.variant_key || "normal",
      intensity: preset.intensity ?? 0.75,
      active_element_ids: [...(preset.active_element_ids || [])],
      active_layers: [...(preset.active_layers || [])],
      volumes: { ...(preset.volumes || this.store.state.session.volumes) },
      stinger_asset_id: preset.stinger_asset_id || null,
    };

    this.store.updateSession(patch);
    await this.engine.applyFullState(this.store.state.session);
    if (this.onPresetApplied) {
      await this.onPresetApplied(preset);
    }
    this.render();
  }

  /** Cria um novo preset capturando o estado atual da sessão e campos da cena. */
  async createFromCurrent() {
    const { session, presets } = this.store.state;
    const idxLabel = String(presets.length + 1).padStart(2, "0");
    const objective = document.getElementById("sceneObjective")?.value || "";
    const threat = document.getElementById("sceneThreat")?.value || "";

    try {
      const created = await this.api.createPreset({
        campaign_id: session.active_campaign_id,
        name: `${idxLabel}. NOVA CENA`,
        mood_zone_id: session.mood_zone_id,
        combat_mode: session.combat_mode,
        environment_id: session.environment_id,
        variant_key: session.variant_key,
        intensity: session.intensity,
        active_element_ids: session.active_element_ids,
        active_layers: session.active_layers,
        volumes: session.volumes,
        stinger_asset_id: session.stinger_asset_id,
        scene_objective: objective,
        scene_threat_clock: threat,
      });

      this.store.update({ presets: [...presets, created] });
      this.store.updateSession({ active_preset_id: created.id, is_preset_modified: false });
      await this.api.putSessionState(this.store.state.session);
      showToast(`Preset "${created.name}" criado.`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao criar preset.", "warn");
    }
  }

  /** Sobrescreve o preset ativo com o estado atual após confirmação. */
  async overwritePreset(presetId) {
    const { session, presets } = this.store.state;
    const objective = document.getElementById("sceneObjective")?.value || "";
    const threat = document.getElementById("sceneThreat")?.value || "";

    try {
      const updated = await this.api.updatePreset(presetId, {
        mood_zone_id: session.mood_zone_id,
        combat_mode: session.combat_mode,
        environment_id: session.environment_id,
        variant_key: session.variant_key,
        intensity: session.intensity,
        active_element_ids: session.active_element_ids,
        active_layers: session.active_layers,
        volumes: session.volumes,
        stinger_asset_id: session.stinger_asset_id,
        scene_objective: objective,
        scene_threat_clock: threat,
      });

      const nextPresets = presets.map((p) => (p.id === presetId ? updated : p));
      this.store.update({ presets: nextPresets });
      this.store.updateSession({ is_preset_modified: false });
      await this.api.putSessionState(this.store.state.session);
      showToast(`Preset "${updated.name}" atualizado.`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao atualizar preset.", "warn");
    }
  }

  /** Renomeia o preset ativo. */
  async renameActivePreset() {
    const preset = this._getActivePreset();
    if (!preset) return;
    const nextName = window.prompt("Novo nome do preset:", preset.name);
    if (!nextName || !nextName.trim()) return;
    try {
      const updated = await this.api.updatePreset(preset.id, { name: nextName.trim() });
      const nextPresets = this.store.state.presets.map((p) => (p.id === preset.id ? updated : p));
      this.store.update({ presets: nextPresets });
      showToast(`Preset renomeado para "${updated.name}".`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao renomear preset.", "warn");
    }
  }

  /** Duplica o preset ativo. */
  async duplicateActivePreset() {
    const preset = this._getActivePreset();
    if (!preset) return;
    try {
      const copy = await this.api.duplicatePreset(preset.id);
      this.store.update({ presets: [...this.store.state.presets, copy] });
      await this.applyPreset(copy.id);
      showToast(`Preset duplicado: "${copy.name}".`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao duplicar preset.", "warn");
    }
  }

  /** Reordena o preset ativo para esquerda (-1) ou direita (+1). */
  async moveActivePreset(delta) {
    const presets = [...this.store.state.presets];
    const activeId = this.store.state.session.active_preset_id;
    const idx = presets.findIndex((p) => p.id === activeId);
    const targetIdx = idx + delta;
    if (idx < 0 || targetIdx < 0 || targetIdx >= presets.length) return;

    const [moved] = presets.splice(idx, 1);
    presets.splice(targetIdx, 0, moved);
    try {
      const reordered = await this.api.reorderPresets(presets.map((p) => p.id));
      this.store.update({ presets: reordered });
    } catch (err) {
      showToast(err.message || "Falha ao reordenar presets.", "warn");
    }
  }

  /** Exclui o preset ativo após confirmação. */
  async deleteActivePreset() {
    const preset = this._getActivePreset();
    if (!preset) return;
    if (!window.confirm(`Excluir o preset "${preset.name}"?`)) return;
    try {
      await this.api.deletePreset(preset.id);
      const remaining = this.store.state.presets.filter((p) => p.id !== preset.id);
      this.store.update({ presets: remaining });
      this.store.updateSession({
        active_preset_id: remaining[0]?.id || null,
        is_preset_modified: false,
      });
      await this.api.putSessionState(this.store.state.session);
      showToast(`Preset "${preset.name}" removido.`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao excluir preset.", "warn");
    }
  }

  /** Renderiza a barra de abas de presets no topo. */
  render() {
    const { presets, session } = this.store.state;
    this.tabsContainer.innerHTML = "";

    if (presets.length === 0) {
      const hint = document.createElement("span");
      hint.className = "preset-empty-hint";
      hint.textContent = "Sem presets salvos — clique em + PRESET para salvar o estado atual.";
      this.tabsContainer.appendChild(hint);
      this.btnUpdatePreset.classList.add("is-hidden");
      return;
    }

    presets.forEach((preset) => {
      const isActive = preset.id === session.active_preset_id;
      const isDirty = isActive && Boolean(session.is_preset_modified);
      const btn = document.createElement("button");
      btn.className = `preset-tab ${isActive ? "is-active" : ""} ${isDirty ? "is-dirty" : ""}`;
      btn.title = isDirty ? "Preset modificado (não salvo)" : preset.name;
      btn.innerHTML = `<span class="dirty-indicator"></span><span>${preset.name}</span>`;
      btn.addEventListener("click", () => this.applyPreset(preset.id));
      this.tabsContainer.appendChild(btn);
    });

    const showUpdate = Boolean(session.active_preset_id && session.is_preset_modified);
    this.btnUpdatePreset.classList.toggle("is-hidden", !showUpdate);
  }
}
