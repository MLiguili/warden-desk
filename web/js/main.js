import { ApiClient } from "./api-client.js";
import { AudioEngine } from "./audio-engine/index.js";
import { StateStore } from "./state-store.js";

/**
 * Bootstrap mínimo da M0: valida comunicação com /api/health e instancia os módulos base.
 */
async function bootstrap() {
  const api = new ApiClient();
  const store = new StateStore();
  const engine = new AudioEngine();
  const statusEl = document.getElementById("health-status");

  try {
    const health = await api.getHealth();
    statusEl.textContent = `ONLINE // ${health.app} v${health.version} | audio_dir=${health.audio_dir_exists ? "OK" : "AUSENTE"} | audio_locked=${engine.isLocked} | mood=${store.state.moodZoneId}`;
  } catch (err) {
    statusEl.textContent = `ERRO DE CONEXÃO: ${err.message}`;
  }
}

bootstrap();
