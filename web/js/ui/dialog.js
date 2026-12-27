/**
 * Diálogos modais escuros do design system (BUG-11 — substitui prompt/confirm nativos).
 */

/** @type {((value: any) => void) | null} */
let activeResolver = null;
let listenersBound = false;

/** Fecha o modal resolvendo a promise pendente com o valor informado. @private */
function closeDialog(result) {
  const backdrop = document.getElementById("appDialogModal");
  backdrop?.classList.remove("is-open");
  if (activeResolver) {
    const resolve = activeResolver;
    activeResolver = null;
    resolve(result);
  }
}

/** Garante que os listeners globais do modal `#appDialogModal` sejam registrados 1 vez. @private */
function ensureBound() {
  if (listenersBound) return;
  const backdrop = document.getElementById("appDialogModal");
  const form = document.getElementById("appDialogForm");
  const input = document.getElementById("appDialogInput");
  const btnCancel = document.getElementById("btnAppDialogCancel");

  btnCancel?.addEventListener("click", () => {
    closeDialog(backdrop?.dataset.mode === "prompt" ? null : false);
  });

  backdrop?.addEventListener("click", (e) => {
    if (e.target === backdrop) {
      closeDialog(backdrop.dataset.mode === "prompt" ? null : false);
    }
  });

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    if (backdrop?.dataset.mode === "prompt") {
      closeDialog(input ? input.value : "");
    } else {
      closeDialog(true);
    }
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && backdrop?.classList.contains("is-open")) {
      closeDialog(backdrop.dataset.mode === "prompt" ? null : false);
    }
  });

  listenersBound = true;
}

/**
 * Abre modal de confirmação escuro sem bloquear a thread JS/áudio.
 * @param {{ title?: string, message: string, confirmLabel?: string, danger?: boolean }} opts
 * @returns {Promise<boolean>}
 */
export function showConfirmDialog({
  title = "CONFIRMAR AÇÃO",
  message,
  confirmLabel = "CONFIRMAR",
  danger = true,
}) {
  ensureBound();
  const backdrop = document.getElementById("appDialogModal");
  if (!backdrop) return Promise.resolve(false);
  if (activeResolver) closeDialog(false);

  backdrop.dataset.mode = "confirm";
  document.getElementById("appDialogTitle").textContent = title;
  const msgEl = document.getElementById("appDialogMessage");
  msgEl.textContent = message;
  msgEl.classList.remove("is-hidden");
  document.getElementById("appDialogInputGroup").classList.add("is-hidden");

  const confirmBtn = document.getElementById("btnAppDialogConfirm");
  confirmBtn.textContent = confirmLabel;
  confirmBtn.className = `btn btn--sm ${danger ? "btn--danger" : "btn--primary"}`;

  backdrop.classList.add("is-open");
  confirmBtn.focus();

  return new Promise((resolve) => {
    activeResolver = resolve;
  });
}

/**
 * Abre modal escuro de entrada de texto (substitui `window.prompt`).
 * @param {{ title: string, label?: string, defaultValue?: string, confirmLabel?: string }} opts
 * @returns {Promise<string | null>}
 */
export function showPromptDialog({
  title,
  label = "NOVO NOME",
  defaultValue = "",
  confirmLabel = "SALVAR",
}) {
  ensureBound();
  const backdrop = document.getElementById("appDialogModal");
  if (!backdrop) return Promise.resolve(null);
  if (activeResolver) closeDialog(null);

  backdrop.dataset.mode = "prompt";
  document.getElementById("appDialogTitle").textContent = title;
  document.getElementById("appDialogMessage").classList.add("is-hidden");
  document.getElementById("appDialogInputGroup").classList.remove("is-hidden");
  document.getElementById("appDialogInputLabel").textContent = label;

  const input = document.getElementById("appDialogInput");
  input.value = defaultValue;

  const confirmBtn = document.getElementById("btnAppDialogConfirm");
  confirmBtn.textContent = confirmLabel;
  confirmBtn.className = "btn btn--primary btn--sm";

  backdrop.classList.add("is-open");
  input.focus();
  input.select();

  return new Promise((resolve) => {
    activeResolver = resolve;
  });
}
