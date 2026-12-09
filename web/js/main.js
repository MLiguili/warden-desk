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

  const presetsUI = new PresetsUI({
    store,
    engine,
    api,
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

  // Painel Warden recolhível
  const toggleWarden = () => {
    const collapsed = document.body.classList.toggle("warden-collapsed");
    store.update({ wardenPanelOpen: !collapsed });
    const btn = document.getElementById("btnToggleWarden");
    if (btn) btn.textContent = collapsed ? "◂ WARDEN" : "WARDEN ▸";
  };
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

    let initialEnvId = sessionState.environment_id;
    if (!initialEnvId && (library.environments || []).length > 0) {
      initialEnvId = library.environments[0].id;
    }

    const recoveryMode = hasRecoverableSession(sessionState);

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
        ...sessionState,
        environment_id: initialEnvId,
      },
    });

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
