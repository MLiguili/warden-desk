/**
 * Fachada pública do Motor de Áudio Web Audio (ADR-003 / ADR-007).
 * A implementação completa de decks A/B, cache LRU e pool de SFX entra na M1/M2.
 */
export class AudioEngine extends EventTarget {
  /**
   * Inicializa o motor em estado bloqueado (política de autoplay D1).
   */
  constructor() {
    super();
    this.isLocked = true;
    this.ctx = null;
  }

  /**
   * Destrava o AudioContext a partir de um gesto explícito do usuário.
   */
  async unlock() {
    if (!this.ctx) {
      this.ctx = new AudioContext({ latencyHint: "interactive" });
    }
    await this.ctx.resume();
    this.isLocked = false;
    this.dispatchEvent(new CustomEvent("engine:lockChanged", { detail: { locked: false } }));
  }
}
