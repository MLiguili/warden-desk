/**
 * Bootstrap do Cockpit Warden Desk (Vanilla ES Modules, sem build — ADR-007).
 * Conecta `ApiClient`, `StateStore`, `AudioEngine` e módulos de UI.
 */
import { ApiClient } from "./api-client.js";
import { AudioEngine } from "./audio-engine/index.js";
import { StateStore } from "./state-store.js";
import { AmbienceUI } from "./ui/ambience.js";
import { showToast } from "./ui/toast.js";
import { TopbarUI } from "./ui/topbar.js";
import { MoodWheelUI } from "./ui/wheel.js";

/**
 * Inicializa a aplicação carregando configuração e catálogo da API REST.
 */
async function bootstrap() {
  const api = new ApiClient("/api");
  const store = new StateStore();
  const engine = new AudioEngine();

  let syncDebounceTimer = null;

  /** Persiste o snapshot da sessão se a rota `/api/session-state` já estiver disponível. */
  const persistSessionImmediate = async (keepalive = false) => {
    try {
      const updated = await api.putSessionState(store.state.session, keepalive);
      if (updated && typeof updated.version === "number") {
        store.state.session.version = updated.version;
      }
    } catch (err) {
      if (err?.status !== 404) {
        // Silencioso em falhas transitórias sem bloquear a mesa
      }
    }
  };

  const persistSessionDebounced = () => {
    if (syncDebounceTimer) clearTimeout(syncDebounceTimer);
    syncDebounceTimer = setTimeout(() => {
      persistSessionImmediate(false);
    }, 500);
  };

  window.addEventListener("pagehide", () => {
    persistSessionImmediate(true);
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

  // Fechar painel Warden recolhível (placeholder até M3)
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
    const [config, library] = await Promise.all([api.getConfig(), api.getLibrary()]);
    engine.setConfig(config);
    engine.setLibrary(library);

    // Seleciona primeiro ambiente disponível caso sessão ainda esteja sem ambiente
    let initialEnvId = store.state.session.environment_id;
    if (!initialEnvId && (library.environments || []).length > 0) {
      initialEnvId = library.environments[0].id;
    }

    store.update({ config, library });
    store.updateSession({
      environment_id: initialEnvId,
      is_preset_modified: false,
    });

    const errCount = library.validation?.errors?.length || 0;
    if (errCount > 0) {
      showToast(
        `${errCount} asset(s) indisponível(is) na biblioteca. Clique em BIBLIOTECA para detalhes.`,
        "warn"
      );
    }
  } catch (err) {
    showToast(`Falha ao carregar catálogo inicial: ${err.message}`, "warn");
  }

  wheelUI.render();
  ambienceUI.render();
}

bootstrap();
