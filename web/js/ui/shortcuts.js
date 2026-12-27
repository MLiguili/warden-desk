/**
 * Atalhos globais de teclado essenciais para mesa (Issue #6 — KISS).
 *
 * Mapeamento fixo:
 * - `Space`: Panic Mute
 * - `C`: Alternar Modo Combate
 * - `S`: Disparar Stinger ativo
 * - `1`..`9`: Disparar SFX favoritos (1º ao 9º na ordem da biblioteca)
 */

const BLOCKING_OVERLAY_SELECTORS = [
  "#libraryModal.is-open",
  "#configModal.is-open",
  "#confirmPresetModal.is-open",
  "#appDialogModal.is-open",
  "#presetEditorDrawer.is-open",
];

/**
 * Verifica se um elemento é um campo editável onde atalhos devem ser ignorados.
 * @param {EventTarget | Element | null} el
 * @returns {boolean}
 */
function isEditableElement(el) {
  if (!el || !(el instanceof Element)) return false;
  const tag = el.tagName?.toLowerCase();
  if (tag === "input" || tag === "textarea" || tag === "select") return true;
  if (el.isContentEditable) return true;
  return Boolean(el.closest('[contenteditable="true"]'));
}

/**
 * Verifica se existe algum modal ou drawer de edição aberto bloqueando atalhos.
 * @returns {boolean}
 */
function hasBlockingOverlay() {
  return BLOCKING_OVERLAY_SELECTORS.some((sel) => Boolean(document.querySelector(sel)));
}

/**
 * Controlador dos atalhos globais de teclado do cockpit.
 */
export class ShortcutsUI {
  /**
   * @param {{
   *   store: import("../state-store.js").StateStore,
   *   sfxUI: import("./sfx.js").SfxUI,
   *   onTogglePanic: () => void,
   *   onToggleCombat: () => void
   * }} deps
   */
  constructor({ store, sfxUI, onTogglePanic, onToggleCombat }) {
    this.store = store;
    this.sfxUI = sfxUI;
    this.onTogglePanic = onTogglePanic;
    this.onToggleCombat = onToggleCombat;

    this._onKeyDown = (event) => this._handleKeyDown(event);
    window.addEventListener("keydown", this._onKeyDown);
  }

  /**
   * Filtra eventos em campos editáveis, modificadores ou modais abertos.
   * @param {KeyboardEvent} event
   * @private
   */
  _handleKeyDown(event) {
    if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
    if (isEditableElement(event.target) || isEditableElement(document.activeElement)) return;
    if (hasBlockingOverlay()) return;

    const key = (event.key || "").toLowerCase();

    if (event.code === "Space" || key === " ") {
      event.preventDefault();
      this.onTogglePanic();
      return;
    }

    if (key === "c") {
      this.onToggleCombat();
      return;
    }

    if (key === "s") {
      this.sfxUI.triggerActiveStinger();
      return;
    }

    if (/^[1-9]$/.test(key)) {
      const idx = Number(key) - 1;
      const favs = this.sfxUI.getFavoriteAssets();
      const target = favs[idx];
      if (target) {
        this.sfxUI.triggerById(target.id);
      }
    }
  }
}
