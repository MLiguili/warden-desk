/**
 * Bootstrap do Cockpit Warden Desk (Vanilla ES Modules, sem build — ADR-007).
 * Conecta `ApiClient`, `StateStore`, `AudioEngine` e módulos de UI (M1 + M2).
 */
import { ApiClient } from "./api-client.js";
import { AudioEngine } from "./audio-engine/index.js";
import { StateStore } from "./state-store.js";
import { AmbienceUI } from "./ui/ambience.js";
import { ModalsUI } from "./ui/modals.js";
import { PresetsUI } from "./ui/presets.js";
import { PresetEditorUI } from "./ui/preset-editor.js";
import { SfxUI } from "./ui/sfx.js";
import { showToast } from "./ui/toast.js";
import { TopbarUI } from "./ui/topbar.js";
import { WardenUI } from "./ui/warden.js";
import { MoodWheelUI } from "./ui/wheel.js";

/**
 * Determina se o snapshot carregado representa uma sessão anterior restaurável pós-F5 (D6 / NF6).
 * @param {object} sessionState
 * @returns {boolean}
 */
function hasRecoverableSession(sessionState) {
  if (!sessionState) return false;
  return (
    sessionState.version > 1 ||
    sessionState.mood_zone_id !== "silence" ||
    Boolean(sessionState.combat_mode) ||
    Boolean(sessionState.environment_id) ||
    Boolean(sessionState.active_preset_id)
  );
}

/**
 * Valida defensivamente IDs do estado restaurado contra o catálogo atual (Issue #2).
 * Evita erros 404 em cascata quando o usuário alterna `WARDEN_AUDIO_DIR`.
 * @param {object} sessionState
 * @param {object} library
 * @returns {{ sanitized: object, notes: string[] }}
 */
function sanitizeSessionAgainstLibrary(sessionState, library) {
  const notes = [...(sessionState?.fallback_notes || [])];
  const next = { ...sessionState };

  const zonesById = new Map((library?.zones || []).map((z) => [z.id, z]));
  const envs = library?.environments || [];
  const envsById = new Map(envs.map((env) => [env.id, env]));
  const layerIds = new Set(
    (library?.layers || []).filter((l) => l.available).map((l) => l.id)
  );
  const stingerIds = (library?.stingers || [])
    .filter((s) => s.available)
    .map((s) => s.id);

  if (next.mood_zone_id && next.mood_zone_id !== "silence") {
    const zMeta = zonesById.get(next.mood_zone_id);
    if (!zMeta || zMeta.track_count === 0) {
      next.mood_zone_id = "silence";
      notes.push("Zona de mood anterior indisponível.");
    }
  }

  if (next.combat_mode) {
    const combatMeta = zonesById.get("combat");
    if (!combatMeta || combatMeta.track_count === 0) {
      next.combat_mode = false;
      notes.push("Modo Combate sem faixas disponíveis.");
    }
  }

  let envObj = next.environment_id ? envsById.get(next.environment_id) : null;
  if (next.environment_id && !envObj) {
    envObj = envs[0] || null;
    next.environment_id = envObj ? envObj.id : null;
    next.active_element_ids = [];
    notes.push("Ambiente anterior substituído.");
  }

  if (envObj) {
    if (!envObj.variants?.[next.variant_key]) {
      const varKeys = Object.keys(envObj.variants || {});
      next.variant_key = envObj.variants?.normal ? "normal" : varKeys[0] || "normal";
    }
    const validElems = new Set(
      (envObj.elements || []).filter((el) => el.available).map((el) => el.id)
    );
    next.active_element_ids = (next.active_element_ids || []).filter((id) =>
      validElems.has(id)
    );
  } else {
    next.variant_key = "normal";
    next.active_element_ids = [];
  }

  const prevLayersLen = (next.active_layers || []).length;
  next.active_layers = (next.active_layers || []).filter((slot) =>
    layerIds.has(slot?.asset_id)
  );
  if (next.active_layers.length !== prevLayersLen) {
    notes.push("Camadas órfãs removidas.");
  }

  if (next.stinger_asset_id && !stingerIds.includes(next.stinger_asset_id)) {
    next.stinger_asset_id = stingerIds[0] || null;
    notes.push("Stinger anterior substituído.");
  }

  return { sanitized: next, notes };
}

/**
 * Inicializa o cockpit carregando configuração, catálogo, estado da sessão e presets.
 */
async function bootstrap() {
  const api = new ApiClient("/api");
  const store = new StateStore();
  const engine = new AudioEngine();

  // Telemetria de erros JS/Web Audio para `data/warden_desk.log` (Issue #3)
  let isReportingClientError = false;
  const reportClientError = (payload) => {
    if (isReportingClientError) return;
    isReportingClientError = true;
    api.sendClientLog(payload).finally(() => {
      isReportingClientError = false;
    });
  };

  window.addEventListener("error", (event) => {
    reportClientError({
      level: "error",
      source: "window.onerror",
      message: event.message || "Erro não tratado de JavaScript",
      stack: event.error?.stack || `${event.filename || ""}:${event.lineno || 0}:${event.colno || 0}`,
    });
  });

  window.addEventListener("unhandledrejection", (event) => {
    const reason = event.reason;
    reportClientError({
      level: "error",
      source: "unhandledrejection",
      message: reason?.message || String(reason || "Promise rejeitada sem tratamento"),
      stack: reason?.stack || null,
    });
  });

  engine.addEventListener("engine:assetError", (event) => {
    reportClientError({
      level: "warn",
      source: "engine:assetError",
      message: `${event.detail?.assetId || "asset"}: ${event.detail?.reason || "Falha de áudio"}`,
    });
  });

  let syncDebounceTimer = null;

  /** Persiste o snapshot da sessão no backend SQLite. */
  const persistSessionImmediate = async (keepalive = false) => {
    try {
      const updated = await api.putSessionState(store.state.session, keepalive);
      if (updated && typeof updated.version === "number") {
        store.state.session.version = updated.version;
      }
    } catch {
      // Falha transitória local não interrompe a operação de mesa
    }
  };

  /** Agenda persistência debounced (500 ms) para sliders contínuos (ADR-006). */
  const persistSessionDebounced = () => {
    if (syncDebounceTimer) clearTimeout(syncDebounceTimer);
    syncDebounceTimer = setTimeout(() => {
      persistSessionImmediate(false);
    }, 500);
  };

  window.addEventListener("pagehide", () => {
    persistSessionImmediate(true);
  });

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") {
      persistSessionImmediate(true);
    }
  });

  const handleUnlockSession = async () => {
    await engine.unlock();
    await engine.applyFullState(store.state.session);
  };

  new TopbarUI({
    store,
    engine,
    onUnlockSession: handleUnlockSession,
    onDiscreteChange: () => persistSessionImmediate(false),
    onContinuousChange: persistSessionDebounced,
  });

  const wheelUI = new MoodWheelUI({
    store,
    engine,
    onZoneConfirmed: () => persistSessionImmediate(false),
    onCombatToggled: () => persistSessionImmediate(false),
  });

  const ambienceUI = new AmbienceUI({
    store,
    engine,
    api,
    onDiscreteChange: () => persistSessionImmediate(false),
    onContinuousChange: persistSessionDebounced,
  });

  const sfxUI = new SfxUI({ store, engine, api });

  let presetsUI = null;
  const presetEditorUI = new PresetEditorUI({
    store,
    api,
    onSaveAndPlay: async (savedPreset) => {
      if (presetsUI) {
        await presetsUI.applyPreset(savedPreset.id);
      }
    },
  });

  presetsUI = new PresetsUI({
    store,
    engine,
    api,
    onPreparePreset: () => presetEditorUI.openForCreate(),
    onEditPreset: (presetId) => presetEditorUI.openForEdit(presetId),
    onPresetApplied: async (preset) => {
      const objInput = document.getElementById("sceneObjective");
      const threatInput = document.getElementById("sceneThreat");
      if (objInput) objInput.value = preset.scene_objective || "";
      if (threatInput) threatInput.value = preset.scene_threat_clock || "";
      await persistSessionImmediate(false);
    },
  });

  new ModalsUI({ store, engine, api });
  const wardenUI = new WardenUI({ store, api });

  // Painéis laterais recolhíveis (mutuamente exclusivos — Issue #20)
  const applyPanelState = ({ soundCollapsed, wardenCollapsed }) => {
    const safeWardenCollapsed = soundCollapsed ? false : wardenCollapsed;
    const safeSoundCollapsed = safeWardenCollapsed ? false : soundCollapsed;

    document.body.classList.toggle("is-sound-collapsed", safeSoundCollapsed);
    document.body.classList.toggle("warden-collapsed", safeWardenCollapsed);
    store.update({
      soundManagerOpen: !safeSoundCollapsed,
      wardenPanelOpen: !safeWardenCollapsed,
    });

    const btnSound = document.getElementById("btnToggleSound");
    if (btnSound) btnSound.textContent = safeSoundCollapsed ? "SOM ▸" : "◂ SOM";

    const btnWarden = document.getElementById("btnToggleWarden");
    if (btnWarden) btnWarden.textContent = safeWardenCollapsed ? "◂ WARDEN" : "WARDEN ▸";
  };

  const toggleSound = () => {
    const nextSoundCollapsed = !document.body.classList.contains("is-sound-collapsed");
    applyPanelState({
      soundCollapsed: nextSoundCollapsed,
      wardenCollapsed: nextSoundCollapsed
        ? false
        : document.body.classList.contains("warden-collapsed"),
    });
  };

  const toggleWarden = () => {
    const nextWardenCollapsed = !document.body.classList.contains("warden-collapsed");
    applyPanelState({
      soundCollapsed: nextWardenCollapsed
        ? false
        : document.body.classList.contains("is-sound-collapsed"),
      wardenCollapsed: nextWardenCollapsed,
    });
  };

  document.getElementById("btnToggleSound")?.addEventListener("click", toggleSound);
  document.getElementById("btnExpandSound")?.addEventListener("click", toggleSound);
  document.getElementById("btnToggleWarden")?.addEventListener("click", toggleWarden);
  document.getElementById("btnExpandWarden")?.addEventListener("click", toggleWarden);

  // Fechar modais genéricos
  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById(btn.dataset.closeModal)?.classList.remove("is-open");
    });
  });

  try {
    const [config, library, sessionState, presets, campaigns, crew, bestiary, notes] =
      await Promise.all([
        api.getConfig(),
        api.getLibrary(),
        api.getSessionState(),
        api.listPresets(),
        api.listCampaigns(),
        api.listCrew(),
        api.listBestiary(),
        api.listNotes(),
      ]);

    engine.setConfig(config);
    engine.setLibrary(library);

    const { sanitized: safeSession, notes: fallbackNotes } = sanitizeSessionAgainstLibrary(
      sessionState,
      library
    );

    let initialEnvId = safeSession.environment_id;
    if (!initialEnvId && (library.environments || []).length > 0) {
      initialEnvId = library.environments[0].id;
    }

    const recoveryMode = hasRecoverableSession(safeSession);

    store.update({
      config,
      library,
      presets,
      campaigns,
      crew,
      bestiary,
      notes,
      recoveryMode,
      session: {
        ...safeSession,
        environment_id: initialEnvId,
      },
    });

    if (fallbackNotes.length > 0) {
      showToast(
        "Biblioteca alterada — estado restaurado com fallback seguro.",
        "info",
        5000
      );
    }

    if (sessionState.active_preset_id) {
      const activePreset = presets.find((p) => p.id === sessionState.active_preset_id);
      if (activePreset) {
        const objInput = document.getElementById("sceneObjective");
        const threatInput = document.getElementById("sceneThreat");
        if (objInput) objInput.value = activePreset.scene_objective || "";
        if (threatInput) threatInput.value = activePreset.scene_threat_clock || "";
      }
    }

    const errCount = library.validation?.errors?.length || 0;
    if (errCount > 0) {
      showToast(
        `${errCount} asset(s) indisponível(is) na biblioteca. Clique em BIBLIOTECA para detalhes.`,
        "warn"
      );
    }
  } catch (err) {
    showToast(`Falha ao carregar dados iniciais: ${err.message}`, "warn");
  }

  wheelUI.render();
  ambienceUI.render();
  sfxUI.render();
  presetsUI.render();
  wardenUI.render();
}

bootstrap();
