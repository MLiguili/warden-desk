/**
 * Cliente HTTP REST desacoplado do backend FastAPI (ADR-001 / ADR-007).
 */
export class ApiClient {
  /**
   * @param {string} baseUrl - Prefixo base da API.
   */
  constructor(baseUrl = "/api") {
    this.baseUrl = baseUrl;
  }

  /**
   * Executa uma requisição JSON tratando o envelope de erro padrão `{detail: {code, message}}`.
   * @private
   */
  async _request(path, options = {}) {
    const response = await fetch(`${this.baseUrl}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    });
    if (response.status === 204) {
      return null;
    }
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      const msg = payload?.detail?.message || payload?.detail || `HTTP ${response.status}`;
      const err = new Error(String(msg));
      err.status = response.status;
      err.code = payload?.detail?.code || "API_ERROR";
      throw err;
    }
    return payload;
  }

  /** Consulta `/api/health`. */
  getHealth() {
    return this._request("/health");
  }

  /** Consulta `/api/config`. */
  getConfig() {
    return this._request("/config");
  }

  /** Atualiza `/api/config` (modal T7). */
  patchConfig(patch) {
    return this._request("/config", { method: "PATCH", body: JSON.stringify(patch) });
  }

  /** Consulta catálogo consolidado `/api/library`. */
  getLibrary() {
    return this._request("/library");
  }

  /** Consulta relatório de validação E4. */
  getLibraryValidation() {
    return this._request("/library/validation");
  }

  /** Recarrega e revalida `library.yaml`. */
  reloadLibrary() {
    return this._request("/library/reload", { method: "POST" });
  }

  /** Consulta lista de créditos TASL e Markdown pronto. */
  getLibraryCredits() {
    return this._request("/library/credits");
  }

  /** Marca ou desmarca favorito (`environment` ou `sfx`). */
  setFavorite(targetType, targetId, isFavorite) {
    return this._request(`/library/favorites/${targetType}/${encodeURIComponent(targetId)}`, {
      method: "PUT",
      body: JSON.stringify({ is_favorite: Boolean(isFavorite) }),
    });
  }

  /** Cria um ambiente personalizado persistido no SQLite (Issue #15). */
  createEnvironment(data) {
    return this._request("/library/environments", {
      method: "POST",
      body: JSON.stringify(data),
    });
  }

  /** Atualiza um ambiente personalizado existente no SQLite (Issue #15). */
  updateEnvironment(envId, data) {
    return this._request(`/library/environments/${encodeURIComponent(envId)}`, {
      method: "PUT",
      body: JSON.stringify(data),
    });
  }

  /** Exclui um ambiente personalizado do SQLite (Issue #15). */
  deleteEnvironment(envId) {
    return this._request(`/library/environments/${encodeURIComponent(envId)}`, {
      method: "DELETE",
    });
  }

  /** Obtém último `SessionState` persistido. */
  getSessionState() {
    return this._request("/session-state");
  }

  /** Substitui snapshot de `SessionState`. */
  putSessionState(snapshot, keepalive = false) {
    return this._request("/session-state", {
      method: "PUT",
      body: JSON.stringify(snapshot),
      keepalive,
    });
  }

  /** Atualiza parcialmente `SessionState`. */
  patchSessionState(patch) {
    return this._request("/session-state", {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  }

  /** Lista presets ordenados da campanha. */
  listPresets(campaignId = "") {
    const qs = campaignId ? `?campaign_id=${encodeURIComponent(campaignId)}` : "";
    return this._request(`/presets${qs}`);
  }

  /** Cria novo preset de cena. */
  createPreset(data) {
    return this._request("/presets", { method: "POST", body: JSON.stringify(data) });
  }

  /** Atualiza preset existente. */
  updatePreset(presetId, data) {
    return this._request(`/presets/${encodeURIComponent(presetId)}`, {
      method: "PUT",
      body: JSON.stringify(data),
    });
  }

  /** Duplica um preset existente. */
  duplicatePreset(presetId) {
    return this._request(`/presets/${encodeURIComponent(presetId)}/duplicate`, {
      method: "POST",
    });
  }

  /** Reordena abas de presets. */
  reorderPresets(orderedIds) {
    return this._request("/presets/reorder", {
      method: "PATCH",
      body: JSON.stringify({ ordered_ids: orderedIds }),
    });
  }

  /** Remove preset. */
  deletePreset(presetId) {
    return this._request(`/presets/${encodeURIComponent(presetId)}`, {
      method: "DELETE",
    });
  }

  /** Lista campanhas. */
  listCampaigns() {
    return this._request("/campaigns");
  }

  /** Lista tripulantes da campanha. */
  listCrew(campaignId = "") {
    const qs = campaignId ? `?campaign_id=${encodeURIComponent(campaignId)}` : "";
    return this._request(`/crew${qs}`);
  }

  /** Cria tripulante. */
  createCrewMember(data) {
    return this._request("/crew", { method: "POST", body: JSON.stringify(data) });
  }

  /** Atualiza tripulante inline. */
  patchCrewMember(crewId, patch) {
    return this._request(`/crew/${encodeURIComponent(crewId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
  }

  /** Remove tripulante. */
  deleteCrewMember(crewId) {
    return this._request(`/crew/${encodeURIComponent(crewId)}`, { method: "DELETE" });
  }

  /** Lista/busca criaturas no Bestiário global. */
  listBestiary(query = "") {
    const qs = query ? `?q=${encodeURIComponent(query)}` : "";
    return this._request(`/bestiary${qs}`);
  }

  /** Cria criatura no Bestiário. */
  createCreature(data) {
    return this._request("/bestiary", { method: "POST", body: JSON.stringify(data) });
  }

  /** Atualiza criatura no Bestiário. */
  updateCreature(creatureId, patch) {
    return this._request(`/bestiary/${encodeURIComponent(creatureId)}`, {
      method: "PUT",
      body: JSON.stringify(patch),
    });
  }

  /** Remove criatura do Bestiário. */
  deleteCreature(creatureId) {
    return this._request(`/bestiary/${encodeURIComponent(creatureId)}`, { method: "DELETE" });
  }

  /** Lista notas de sessão com filtros opcionais de campanha, categoria e busca. */
  listNotes(params = "") {
    if (typeof params === "string") {
      const qs = params ? `?campaign_id=${encodeURIComponent(params)}` : "";
      return this._request(`/notes${qs}`);
    }
    const search = new URLSearchParams();
    if (params?.campaignId) search.set("campaign_id", params.campaignId);
    if (params?.category && params.category !== "all") search.set("category", params.category);
    if (params?.q && params.q.trim()) search.set("q", params.q.trim());
    const qs = search.toString();
    return this._request(`/notes${qs ? `?${qs}` : ""}`);
  }

  /** Cria nota de sessão. */
  createNote(data) {
    return this._request("/notes", { method: "POST", body: JSON.stringify(data) });
  }

  /** Atualiza nota de sessão (autosave). */
  updateNote(noteId, data) {
    return this._request(`/notes/${encodeURIComponent(noteId)}`, {
      method: "PUT",
      body: JSON.stringify(data),
    });
  }

  /** Exclui nota de sessão pelo ID. */
  deleteNote(noteId) {
    return this._request(`/notes/${encodeURIComponent(noteId)}`, { method: "DELETE" });
  }

  /**
   * Envia um erro/evento do navegador para registro em `data/warden_desk.log`.
   * Nunca lança exceção para evitar loops recursivos de erro.
   * @param {{ level?: "error"|"warn"|"info", source?: string, message: string, stack?: string, url?: string }} payload
   */
  async sendClientLog(payload) {
    try {
      await fetch(`${this.baseUrl}/logs/client`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          level: payload.level || "error",
          source: String(payload.source || "window").slice(0, 64),
          message: String(payload.message || "Erro desconhecido").slice(0, 1000),
          stack: payload.stack ? String(payload.stack).slice(0, 4000) : null,
          url: payload.url ? String(payload.url).slice(0, 300) : window.location.pathname,
        }),
        keepalive: true,
      });
    } catch {
      // Silencioso para não gerar recursão de erro
    }
  }
}
