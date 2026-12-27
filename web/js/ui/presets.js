/**
 * Módulo UI de Presets de Cena (Abas no topo, marcador ● modificado, aplicar em 1 clique — D5).
 */
import { showConfirmDialog, showPromptDialog } from "./dialog.js";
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
   *   onPresetApplied?: (preset: object) => Promise<void>,
   *   onPreparePreset?: () => void,
   *   onEditPreset?: (presetId: string) => void
   * }} deps
   */
  constructor({ store, engine, api, onPresetApplied, onPreparePreset, onEditPreset }) {
    this.store = store;
    this.engine = engine;
    this.api = api;
    this.onPresetApplied = onPresetApplied;
    this.onPreparePreset = onPreparePreset;
    this.onEditPreset = onEditPreset;

    this.tabsContainer = document.getElementById("presetsTabs");
    this.btnUpdatePreset = document.getElementById("btnUpdatePreset");
    this.btnPreparePreset = document.getElementById("btnPreparePreset");
    this.btnNewPreset = document.getElementById("btnNewPreset");
    this.btnPresetActions = document.getElementById("btnPresetActions");
    this.actionsPopover = document.getElementById("presetActionsPopover");
    this.actionsTitle = document.getElementById("presetActionsTitle");
    this.confirmModal = document.getElementById("confirmPresetModal");
    this.confirmText = document.getElementById("confirmPresetText");

    /** @type {string | null} */
    this.actionTargetPresetId = null;

    this._bindEvents();
  }

  /** Registra ações de criar, preparar, editar em silêncio, duplicar, reordenar e excluir presets. @private */
  _bindEvents() {
    this.btnNewPreset.addEventListener("click", () => this.createFromCurrent());
    this.btnPreparePreset?.addEventListener("click", () => this.onPreparePreset?.());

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

    this.btnPresetActions?.addEventListener("click", () => {
      const active = this._getActivePreset();
      if (!active) {
        showToast("Selecione ou prepare um preset primeiro.", "info");
        return;
      }
      if (
        this.actionsPopover.classList.contains("is-open") &&
        this.actionTargetPresetId === active.id
      ) {
        this.actionsPopover.classList.remove("is-open");
        return;
      }
      this._openActionsForPreset(active.id);
    });

    this.actionsPopover.querySelector('[data-action="close-overlay"]')?.addEventListener("click", () => {
      this.actionsPopover.classList.remove("is-open");
    });

    this.actionsPopover
      .querySelector('[data-action="preset-edit-blind"]')
      ?.addEventListener("click", () => {
        const target = this._getActionTargetPreset();
        this.actionsPopover.classList.remove("is-open");
        if (target && this.onEditPreset) {
          this.onEditPreset(target.id);
        }
      });

    this.actionsPopover
      .querySelector('[data-action="preset-prepare-new"]')
      ?.addEventListener("click", () => {
        this.actionsPopover.classList.remove("is-open");
        this.onPreparePreset?.();
      });

    this.actionsPopover.querySelector('[data-action="preset-rename"]')?.addEventListener("click", () => {
      const target = this._getActionTargetPreset();
      this.actionsPopover.classList.remove("is-open");
      if (target) this.renamePreset(target.id);
    });

    this.actionsPopover
      .querySelector('[data-action="preset-duplicate"]')
      ?.addEventListener("click", () => {
        const target = this._getActionTargetPreset();
        this.actionsPopover.classList.remove("is-open");
        if (target) this.duplicatePreset(target.id);
      });

    this.actionsPopover
      .querySelector('[data-action="preset-move-left"]')
      ?.addEventListener("click", () => {
        const target = this._getActionTargetPreset();
        this.actionsPopover.classList.remove("is-open");
        if (target) this.movePreset(target.id, -1);
      });

    this.actionsPopover
      .querySelector('[data-action="preset-move-right"]')
      ?.addEventListener("click", () => {
        const target = this._getActionTargetPreset();
        this.actionsPopover.classList.remove("is-open");
        if (target) this.movePreset(target.id, 1);
      });

    this.actionsPopover.querySelector('[data-action="preset-delete"]')?.addEventListener("click", () => {
      const target = this._getActionTargetPreset();
      this.actionsPopover.classList.remove("is-open");
      if (target) this.deletePreset(target.id);
    });

    this.store.addEventListener("state:changed", () => this.render());
  }

  /** Abre o popover de ações mirando um preset específico sem disparar seu áudio. @private */
  _openActionsForPreset(presetId) {
    const preset = this.store.state.presets.find((p) => p.id === presetId);
    if (!preset) return;
    this.actionTargetPresetId = preset.id;
    if (this.actionsTitle) {
      this.actionsTitle.textContent = `AÇÕES: ${preset.name}`;
    }
    this.actionsPopover.classList.add("is-open");
  }

  /** Retorna o preset atualmente selecionado como alvo do popover de ações. @private */
  _getActionTargetPreset() {
    const targetId = this.actionTargetPresetId || this.store.state.session.active_preset_id;
    return this.store.state.presets.find((p) => p.id === targetId) || null;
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

  /** Renomeia o preset informado sem alterar o áudio ao vivo. */
  async renamePreset(presetId) {
    const preset = this.store.state.presets.find((p) => p.id === presetId);
    if (!preset) return;
    const nextName = await showPromptDialog({
      title: "RENOMEAR PRESET",
      label: "NOVO NOME DO PRESET",
      defaultValue: preset.name,
      confirmLabel: "SALVAR",
    });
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

  /** Duplica o preset informado sem interromper o áudio atual. */
  async duplicatePreset(presetId) {
    const preset = this.store.state.presets.find((p) => p.id === presetId);
    if (!preset) return;
    try {
      const copy = await this.api.duplicatePreset(preset.id);
      this.store.update({ presets: [...this.store.state.presets, copy] });
      showToast(`Preset duplicado: "${copy.name}".`, "ok");
    } catch (err) {
      showToast(err.message || "Falha ao duplicar preset.", "warn");
    }
  }

  /** Reordena o preset informado para esquerda (-1) ou direita (+1). */
  async movePreset(presetId, delta) {
    const presets = [...this.store.state.presets];
    const idx = presets.findIndex((p) => p.id === presetId);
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

  /** Exclui o preset informado após confirmação, preservando áudio se era inativo. */
  async deletePreset(presetId) {
    const preset = this.store.state.presets.find((p) => p.id === presetId);
    if (!preset) return;
    const confirmed = await showConfirmDialog({
      title: "EXCLUIR PRESET",
      message: `Excluir o preset "${preset.name}"?`,
      confirmLabel: "EXCLUIR",
    });
    if (!confirmed) return;
    try {
      await this.api.deletePreset(preset.id);
      const remaining = this.store.state.presets.filter((p) => p.id !== preset.id);
      this.store.update({ presets: remaining });
      if (this.store.state.session.active_preset_id === preset.id) {
        this.store.updateSession({
          active_preset_id: remaining[0]?.id || null,
          is_preset_modified: false,
        });
        await this.api.putSessionState(this.store.state.session);
      }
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
      hint.textContent =
        "Sem presets salvos — use + PRESET (atual) ou + PREPARAR (em silêncio).";
      this.tabsContainer.appendChild(hint);
      this.btnUpdatePreset.classList.add("is-hidden");
      return;
    }

    presets.forEach((preset) => {
      const isActive = preset.id === session.active_preset_id;
      const isDirty = isActive && Boolean(session.is_preset_modified);

      const group = document.createElement("div");
      group.className = `preset-tab-group ${isActive ? "is-active" : ""} ${isDirty ? "is-dirty" : ""}`;
      group.dataset.presetId = preset.id;

      const mainBtn = document.createElement("button");
      mainBtn.type = "button";
      mainBtn.className = "preset-tab-main";
      mainBtn.title = isDirty ? "Preset modificado (não salvo)" : preset.name;

      const dirtyDot = document.createElement("span");
      dirtyDot.className = "dirty-indicator";
      const nameSpan = document.createElement("span");
      nameSpan.textContent = preset.name;
      mainBtn.append(dirtyDot, nameSpan);
      mainBtn.addEventListener("click", () => this.applyPreset(preset.id));

      const menuBtn = document.createElement("button");
      menuBtn.type = "button";
      menuBtn.className = "preset-tab-menu";
      menuBtn.title = `Opções de ${preset.name} (editar em silêncio, renomear...)`;
      menuBtn.setAttribute("aria-label", `Opções de ${preset.name}`);
      menuBtn.textContent = "⋮";
      menuBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        if (
          this.actionsPopover.classList.contains("is-open") &&
          this.actionTargetPresetId === preset.id
        ) {
          this.actionsPopover.classList.remove("is-open");
          return;
        }
        this._openActionsForPreset(preset.id);
      });

      group.append(mainBtn, menuBtn);
      this.tabsContainer.appendChild(group);
    });

    const showUpdate = Boolean(session.active_preset_id && session.is_preset_modified);
    this.btnUpdatePreset.classList.toggle("is-hidden", !showUpdate);
  }
}
