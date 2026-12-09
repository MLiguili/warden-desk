/**
 * Módulo UI dos Modais T6 (Biblioteca, Validação E4 & Créditos TASL) e T7 (Configurações).
 */
import { showToast } from "./toast.js";

/**
 * Controlador dos modais T6 e T7.
 */
export class ModalsUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   engine: import("../audio-engine/index.js").AudioEngine,
   *   api: import("../api-client.js").ApiClient
   * }} deps
   */
  constructor({ store, engine, api }) {
    this.store = store;
    this.engine = engine;
    this.api = api;

    this.libraryModal = document.getElementById("libraryModal");
    this.librarySummary = document.getElementById("libraryValidationSummary");
    this.libraryTableBody = document.getElementById("libraryTableBody");

    this.configModal = document.getElementById("configModal");
    this.cfgAudioDir = document.getElementById("cfgAudioDir");
    this.cfgCrossfade = document.getElementById("cfgCrossfade");
    this.cfgCombatCrossfade = document.getElementById("cfgCombatCrossfade");
    this.cfgStingerDuck = document.getElementById("cfgStingerDuck");

    this._bindEvents();
  }

  /** Registra ações dos modais T6 e T7. @private */
  _bindEvents() {
    document.getElementById("btnLibrary").addEventListener("click", () => {
      this.renderLibraryModal();
      this.libraryModal.classList.add("is-open");
    });

    document.getElementById("btnRevalidateLibrary").addEventListener("click", async () => {
      try {
        await this.api.reloadLibrary();
        const library = await this.api.getLibrary();
        this.engine.setLibrary(library);
        this.store.update({ library });
        this.renderLibraryModal();
        showToast("Biblioteca revalidada a partir do disco.", "ok");
      } catch (err) {
        showToast(err.message || "Falha ao revalidar biblioteca.", "warn");
      }
    });

    document.getElementById("btnCopyCredits").addEventListener("click", async () => {
      try {
        const credits = await this.api.getLibraryCredits();
        if (navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(credits.markdown);
        }
        showToast("Créditos CC-BY (Markdown) copiados para a área de transferência.", "ok");
      } catch (err) {
        showToast(err.message || "Não foi possível copiar os créditos.", "warn");
      }
    });

    document.getElementById("btnConfig").addEventListener("click", () => {
      this.renderConfigModal();
      this.configModal.classList.add("is-open");
    });

    document.getElementById("btnSaveConfig").addEventListener("click", async () => {
      const crossfade = Number(this.cfgCrossfade.value);
      const combatCrossfade = Number(this.cfgCombatCrossfade.value);
      const stingerDuck = Boolean(this.cfgStingerDuck.checked);

      try {
        const updated = await this.api.patchConfig({
          crossfade_seconds: crossfade,
          combat_crossfade_seconds: combatCrossfade,
          stinger_duck_enabled: stingerDuck,
        });
        this.engine.setConfig(updated);
        this.store.update({ config: updated });
        this.configModal.classList.remove("is-open");
        showToast("Configurações salvas.", "ok");
      } catch (err) {
        showToast(err.message || "Valores fora da faixa permitida.", "warn");
      }
    });
  }

  /** Renderiza a tabela TASL e o resumo de validação E4 no Modal T6. */
  renderLibraryModal() {
    const { library } = this.store.state;
    const val = library.validation || {};
    const errors = val.errors || [];
    const warnings = val.warnings || [];
    const orphans = val.orphan_files || [];

    this.librarySummary.innerHTML = `
      <span class="stat-badge">ASSETS: ${val.available_count || 0} / ${val.total_assets || 0}</span>
      <span class="stat-badge ${errors.length ? "status-err" : "status-ok"}">ERROS: ${errors.length}</span>
      <span class="stat-badge ${warnings.length ? "status-warn" : ""}">AVISOS: ${warnings.length}</span>
      <span class="stat-badge">ÓRFÃOS: ${orphans.length}</span>
    `;

    this.libraryTableBody.innerHTML = "";
    const assets = library.assets || [];
    if (assets.length === 0) {
      const row = document.createElement("tr");
      row.innerHTML = `<td colspan="4" class="status-warn">Nenhum asset carregado. Verifique WARDEN_AUDIO_DIR/library.yaml.</td>`;
      this.libraryTableBody.appendChild(row);
      return;
    }

    const errorsByAsset = new Map();
    errors.forEach((err) => {
      if (err.asset_id) errorsByAsset.set(err.asset_id, err.code);
    });

    assets.forEach((asset) => {
      const errCode = errorsByAsset.get(asset.id);
      const statusText = asset.available ? "OK" : errCode || "AUSENTE";
      const statusCls = asset.available ? "status-ok" : "status-err";
      const credit = asset.credit || {};
      const modText = credit.modified ? " · Modificado" : "";
      const creditLine = `${credit.author || "—"} (${credit.license || "—"})${modText}`;

      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${asset.title}</td>
        <td>${asset.type}${asset.zone_id ? ` (${asset.zone_id})` : ""}</td>
        <td class="${statusCls}">${statusText}</td>
        <td>${creditLine}</td>
      `;
      this.libraryTableBody.appendChild(tr);
    });
  }

  /** Preenche os campos do Modal T7 com as preferências atuais. */
  renderConfigModal() {
    const { config } = this.store.state;
    this.cfgAudioDir.value = config.audio_dir_display || "Não configurado";
    this.cfgCrossfade.value = String(config.crossfade_seconds ?? 3.0);
    this.cfgCombatCrossfade.value = String(config.combat_crossfade_seconds ?? 1.2);
    this.cfgStingerDuck.checked = Boolean(config.stinger_duck_enabled ?? true);
  }
}
