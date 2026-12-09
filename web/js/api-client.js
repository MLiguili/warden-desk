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
   * Consulta o endpoint de saúde do servidor local.
   * @returns {Promise<{status: string, app: string, version: string, audio_dir_exists: boolean}>}
   */
  async getHealth() {
    const response = await fetch(`${this.baseUrl}/health`);
    if (!response.ok) {
      throw new Error(`Falha ao consultar /health: HTTP ${response.status}`);
    }
    return response.json();
  }
}
