/**
 * StateStore reativo do front-end (ADR-006 / ADR-007).
 * Centraliza o catálogo, configurações, estado durável da sessão e estados efêmeros da UI.
 */
export class StateStore extends EventTarget {
  /**
   * Inicializa o store com valores padrão seguros.
   */
  constructor() {
    super();
    this.state = {
      config: {
        crossfade_seconds: 3.0,
        combat_crossfade_seconds: 1.2,
        stinger_duck_enabled: true,
        audio_dir_configured: false,
        audio_dir_display: "",
      },
      library: {
        zones: [],
        environments: [],
        assets: [],
        layers: [],
        sfx: [],
        stingers: [],
        validation: {
          manifest_found: false,
          audio_dir_exists: false,
          total_assets: 0,
          available_count: 0,
          errors: [],
          warnings: [],
          orphan_files: [],
        },
      },
      session: {
        version: 1,
        active_campaign_id: null,
        active_preset_id: null,
        is_preset_modified: false,
        mood_zone_id: "silence",
        previous_mood_zone_id: null,
        combat_mode: false,
        environment_id: null,
        variant_key: "normal",
        intensity: 0.75,
        active_element_ids: [],
        active_layers: [],
        volumes: { master: 0.85, music: 0.75, ambience: 0.75, sfx: 0.85 },
        stinger_asset_id: null,
        is_paused: false,
        is_panic_muted: false,
      },
      presets: [],
      campaigns: [],
      crew: [],
      bestiary: [],
      notes: [],
      // Estados efêmeros de UI
      audioLocked: true,
      recoveryMode: false,
      loadingPercent: 100,
      loadingLabel: "",
      currentTrackTitle: "Sem música / Drone mínimo",
      pendingZoneId: null,
      wardenPanelOpen: true,
      activeWardenTab: "scene",
      openOverlay: "none",
      editingLayerSlot: null,
      ambCategoryFilter: "all",
      ambSearchQuery: "",
      sfxCategoryFilter: "all",
      sfxSearchQuery: "",
      autosaveStatus: "saved",
    };
  }

  /**
   * Atualiza chaves de topo do store e emite `state:changed`.
   * @param {Partial<typeof this.state>} patch
   */
  update(patch) {
    this.state = { ...this.state, ...patch };
    this.dispatchEvent(new CustomEvent("state:changed", { detail: this.state }));
  }

  /**
   * Atualiza parcialmente `state.session` e recalcula `is_preset_modified`.
   * @param {Partial<typeof this.state.session>} sessionPatch
   */
  updateSession(sessionPatch) {
    const nextSession = {
      ...this.state.session,
      ...sessionPatch,
      volumes: sessionPatch.volumes
        ? { ...this.state.session.volumes, ...sessionPatch.volumes }
        : this.state.session.volumes,
    };
    if (sessionPatch.is_preset_modified === undefined) {
      nextSession.is_preset_modified = this.computePresetModified(nextSession);
    }
    this.state = { ...this.state, session: nextSession };
    this.dispatchEvent(
      new CustomEvent("state:sessionChanged", { detail: { session: nextSession } })
    );
    this.dispatchEvent(new CustomEvent("state:changed", { detail: this.state }));
  }

  /**
   * Compara o estado atual do mix com o snapshot do preset ativo.
   * @param {object} session
   * @returns {boolean}
   */
  computePresetModified(session = this.state.session) {
    if (!session.active_preset_id) return false;
    const preset = this.state.presets.find((p) => p.id === session.active_preset_id);
    if (!preset) return false;

    const sameElements =
      JSON.stringify([...(session.active_element_ids || [])].sort()) ===
      JSON.stringify([...(preset.active_element_ids || [])].sort());
    const sameLayers =
      JSON.stringify(session.active_layers || []) ===
      JSON.stringify(preset.active_layers || []);
    const sameVols =
      Math.abs((session.volumes?.master ?? 0.85) - (preset.volumes?.master ?? 0.85)) < 0.01 &&
      Math.abs((session.volumes?.music ?? 0.75) - (preset.volumes?.music ?? 0.75)) < 0.01 &&
      Math.abs((session.volumes?.ambience ?? 0.75) - (preset.volumes?.ambience ?? 0.75)) < 0.01 &&
      Math.abs((session.volumes?.sfx ?? 0.85) - (preset.volumes?.sfx ?? 0.85)) < 0.01;

    return !(
      session.mood_zone_id === preset.mood_zone_id &&
      Boolean(session.combat_mode) === Boolean(preset.combat_mode) &&
      (session.environment_id || null) === (preset.environment_id || null) &&
      session.variant_key === preset.variant_key &&
      Math.abs((session.intensity ?? 0.75) - (preset.intensity ?? 0.75)) < 0.01 &&
      (session.stinger_asset_id || null) === (preset.stinger_asset_id || null) &&
      sameElements &&
      sameLayers &&
      sameVols
    );
  }
}
