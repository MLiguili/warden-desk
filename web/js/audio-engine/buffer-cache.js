/**
 * Cache LRU de `AudioBuffer` decodificados com teto rígido de 256 MB (ADR-003 / H7).
 * Nunca evicta buffers fixados (`pinned`) nem buffers com vozes ativas (`activeVoices > 0`).
 */
export class BufferCache {
  /**
   * @param {number} maxBytes - Orçamento máximo de RAM em bytes (padrão 256 MB).
   */
  constructor(maxBytes = 256 * 1024 * 1024) {
    this.maxBytes = maxBytes;
    this.totalBytes = 0;
    /** @type {Map<string, { buffer: AudioBuffer, bytes: number, pinned: boolean, activeVoices: number }>} */
    this.entries = new Map();
    /** @type {Map<string, Promise<AudioBuffer>>} */
    this.inFlight = new Map();
  }

  /**
   * Retorna o buffer já decodificado, atualizando sua posição LRU.
   * @param {string} assetId - Identificador do asset.
   * @returns {AudioBuffer | null}
   */
  get(assetId) {
    const entry = this.entries.get(assetId);
    if (!entry) return null;
    this.entries.delete(assetId);
    this.entries.set(assetId, entry);
    return entry.buffer;
  }

  /**
   * Registra uso ativo de uma voz para impedir eviction durante reprodução.
   * @param {string} assetId - Identificador do asset.
   */
  retain(assetId) {
    const entry = this.entries.get(assetId);
    if (entry) {
      entry.activeVoices += 1;
    }
  }

  /**
   * Libera referência de uma voz encerrada (chamado no `onended`).
   * @param {string} assetId - Identificador do asset.
   */
  release(assetId) {
    const entry = this.entries.get(assetId);
    if (entry && entry.activeVoices > 0) {
      entry.activeVoices -= 1;
    }
  }

  /**
   * Carrega via `fetch` e decodifica o asset caso ainda não esteja no cache.
   * @param {string} assetId - ID do asset.
   * @param {string} mediaUrl - URL de streaming/download (`/api/media/{id}`).
   * @param {BaseAudioContext} ctx - Contexto Web Audio ativo.
   * @param {{ pin?: boolean }} options - Se `pin=true`, mantém fixo na RAM (SFX/Stinger).
   * @returns {Promise<AudioBuffer>}
   */
  async getOrDecode(assetId, mediaUrl, ctx, { pin = false } = {}) {
    const existing = this.get(assetId);
    if (existing) {
      if (pin) {
        const entry = this.entries.get(assetId);
        if (entry) entry.pinned = true;
      }
      return existing;
    }

    if (this.inFlight.has(assetId)) {
      return this.inFlight.get(assetId);
    }

    const decodePromise = (async () => {
      const response = await fetch(mediaUrl);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} ao carregar ${assetId}`);
      }
      const arrayBuffer = await response.arrayBuffer();
      const decoded = await ctx.decodeAudioData(arrayBuffer);
      const bytes = decoded.length * decoded.numberOfChannels * 4;
      this._insert(assetId, decoded, bytes, pin);
      return decoded;
    })();

    this.inFlight.set(assetId, decodePromise);
    try {
      return await decodePromise;
    } finally {
      this.inFlight.delete(assetId);
    }
  }

  /**
   * Insere um novo buffer aplicando eviction LRU apenas em itens inativos não fixados.
   * @private
   */
  _insert(assetId, buffer, bytes, pinned) {
    if (this.entries.has(assetId)) {
      const prev = this.entries.get(assetId);
      this.totalBytes -= prev.bytes;
      this.entries.delete(assetId);
    }

    this._evictIfNeeded(bytes);

    this.entries.set(assetId, {
      buffer,
      bytes,
      pinned,
      activeVoices: 0,
    });
    this.totalBytes += bytes;
  }

  /**
   * Remove entradas mais antigas que não estejam fixadas nem em reprodução.
   * @private
   */
  _evictIfNeeded(incomingBytes) {
    if (this.totalBytes + incomingBytes <= this.maxBytes) return;
    for (const [key, entry] of this.entries.entries()) {
      if (entry.pinned || entry.activeVoices > 0) continue;
      this.entries.delete(key);
      this.totalBytes -= entry.bytes;
      if (this.totalBytes + incomingBytes <= this.maxBytes) break;
    }
  }

  /**
   * Retorna uso atual de memória em megabytes para diagnóstico.
   * @returns {number}
   */
  getUsedMB() {
    return Number((this.totalBytes / (1024 * 1024)).toFixed(2));
  }
}
