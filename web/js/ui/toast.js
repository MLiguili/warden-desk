/**
 * Sistema de toasts não bloqueantes no canto inferior esquerdo do Sound Manager.
 */

/**
 * Exibe um toast temporário sem bloquear interação da mesa.
 * @param {string} message - Texto da notificação.
 * @param {"info"|"warn"|"ok"} type - Estilo semântico.
 * @param {number} durationMs - Duração antes de remover automaticamente.
 */
export function showToast(message, type = "info", durationMs = 4000) {
  const stack = document.getElementById("toastStack");
  if (!stack) return;
  const el = document.createElement("div");
  el.className = `toast ${type === "warn" ? "toast--warn" : type === "ok" ? "toast--ok" : ""}`;
  el.textContent = message;
  stack.appendChild(el);
  setTimeout(() => el.remove(), durationMs);
}
