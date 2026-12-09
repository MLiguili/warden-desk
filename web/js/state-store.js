/**
 * StateStore reativo do front-end (ADR-006 / ADR-007).
 * Centraliza o estado desejado da sessão e notifica componentes UI via EventTarget.
 */
export class StateStore extends EventTarget {
  /**
   * Inicializa o store com o estado padrão da sessão.
   */
  constructor() {
    super();
    this.state = {
      // Estado durável do mix (sincronizado com /api/session-state)
      moodZoneId: "silence",
      combatMode: false,
      isPaused: false,
      isPanicMuted: false,
      // Estados efêmeros de UI (alinhados com docs/design/fluxos.md)
      wardenPanelOpen: true,
      activeWardenTab: "scene",
      openOverlay: "none",
      editingLayerSlot: null,
      sfxCategoryFilter: "all",
      sfxSearchQuery: "",
    };
  }

  /**
   * Atualiza parcialmente o estado e emite o evento `state:changed`.
   * @param {Partial<typeof this.state>} patch - Campos alterados.
   */
  update(patch) {
    this.state = { ...this.state, ...patch };
    this.dispatchEvent(new CustomEvent("state:changed", { detail: this.state }));
  }
}
