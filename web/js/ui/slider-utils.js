/**
 * Utilitários de UI para sliders fluidos: preenchimento proporcional da trilha
 * e ajuste fino com a rodinha do mouse (Issue #5).
 */

/**
 * Atualiza a CSS custom property `--slider-pct` para preencher a trilha do slider.
 * @param {HTMLInputElement | null} sliderEl - Input range alvo.
 */
export function updateSliderTrack(sliderEl) {
  if (!sliderEl) return;
  const min = Number(sliderEl.min || 0);
  const max = Number(sliderEl.max || 100);
  const val = Number(sliderEl.value || 0);
  const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
  const clamped = Math.max(0, Math.min(100, pct));
  sliderEl.style.setProperty("--slider-pct", `${clamped.toFixed(1)}%`);
}

/**
 * Habilita ajuste fino via roda do mouse sobre o slider (`Shift` = 0.5%, padrão = 1%).
 * @param {HTMLInputElement | null} sliderEl - Input range alvo.
 * @param {number} defaultDelta - Passo padrão por giro de scroll.
 */
export function attachWheelFineTune(sliderEl, defaultDelta = 1) {
  if (!sliderEl || sliderEl.dataset.wheelBound === "true") return;
  sliderEl.dataset.wheelBound = "true";

  sliderEl.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const min = Number(sliderEl.min || 0);
      const max = Number(sliderEl.max || 100);
      const deltaStep = e.shiftKey ? 0.5 : defaultDelta;
      const direction = e.deltaY < 0 ? 1 : -1;
      const next = Math.max(min, Math.min(max, Number(sliderEl.value || 0) + direction * deltaStep));
      const rounded = Math.round(next * 2) / 2;
      if (rounded === Number(sliderEl.value)) return;
      sliderEl.value = String(rounded);
      updateSliderTrack(sliderEl);
      sliderEl.dispatchEvent(new Event("input", { bubbles: true }));
    },
    { passive: false }
  );
}
