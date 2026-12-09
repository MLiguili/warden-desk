/**
 * Utilitários DSP para o motor Web Audio (ADR-003 + proteções de runtime).
 */

/**
 * Cancela qualquer automação ativa (incluindo `setValueCurveAtTime`) em um `AudioParam`
 * mantendo o valor instantâneo para evitar `NotSupportedError` em ajustes rápidos.
 * @param {AudioParam} param - Parâmetro de áudio alvo (ex.: `gainNode.gain`).
 * @param {number} now - `audioCtx.currentTime` atual.
 */
export function cancelAutomationSafely(param, now) {
  if (typeof param.cancelAndHoldAtTime === "function") {
    try {
      param.cancelAndHoldAtTime(now);
      return;
    } catch {
      // Fallback caso a curva não possa ser segurada pelo backend de áudio
    }
  }
  param.cancelScheduledValues(now);
  param.setValueAtTime(param.value, now);
}

/**
 * Aplica `setTargetAtTime` de forma segura após cancelar qualquer curva ou rampa ativa.
 * @param {AudioParam} param - Parâmetro `gain` do `GainNode`.
 * @param {number} targetValue - Ganho alvo desejado.
 * @param {number} now - `audioCtx.currentTime` atual.
 * @param {number} timeConstant - Constante de tempo em segundos (padrão `0.04`).
 */
export function scheduleSafeTarget(param, targetValue, now, timeConstant = 0.04) {
  cancelAutomationSafely(param, now);
  try {
    param.setTargetAtTime(targetValue, now, timeConstant);
  } catch {
    param.cancelScheduledValues(now);
    param.setValueAtTime(targetValue, now);
  }
}

/**
 * Define um valor imediato em um `AudioParam` cancelando automações anteriores.
 * @param {AudioParam} param - Parâmetro `gain` do `GainNode`.
 * @param {number} value - Ganho instantâneo desejado.
 * @param {number} now - `audioCtx.currentTime` atual.
 */
export function scheduleSafeValue(param, value, now) {
  cancelAutomationSafely(param, now);
  param.setValueAtTime(value, now);
}

/**
 * Gera curvas equal-power (cos / sin) para crossfade sem queda de -3 dB no ponto médio.
 * @param {number} samples - Quantidade de pontos na curva.
 * @returns {{ fadeOut: Float32Array, fadeIn: Float32Array }}
 */
export function buildEqualPowerCurves(samples = 64) {
  const fadeOut = new Float32Array(samples);
  const fadeIn = new Float32Array(samples);
  for (let i = 0; i < samples; i += 1) {
    const t = i / (samples - 1);
    fadeOut[i] = Math.cos(t * 0.5 * Math.PI);
    fadeIn[i] = Math.sin(t * 0.5 * Math.PI);
  }
  return { fadeOut, fadeIn };
}

/**
 * Converte ajuste de ganho em dB (`gain_db`) para fator linear.
 * @param {number} db - Ganho em decibéis (ex.: -3.0, 0.0, +2.0).
 * @returns {number} Multiplicador linear seguro.
 */
export function dbToLinear(db = 0) {
  const safeDb = Number.isFinite(db) ? Math.max(-36, Math.min(12, db)) : 0;
  return Math.pow(10, safeDb / 20);
}

/**
 * Converte valor normalizado de slider (`0..1`) para ganho perceptual (`v^2.2`).
 * Evita que a faixa 50%–100% soe quase igual e suaviza a queda próxima de 0%.
 * @param {number} linearValue - Valor do slider entre `0.0` e `1.0`.
 * @param {number} exponent - Expoente da curva perceptual (padrão `2.2`).
 * @returns {number} Ganho perceptual entre `0.0` e `1.0`.
 */
export function perceptualGain(linearValue, exponent = 2.2) {
  const clamped = Math.max(0, Math.min(1, Number(linearValue) || 0));
  if (clamped <= 0) return 0;
  return Math.pow(clamped, exponent);
}

/**
 * Agenda curva de crossfade de forma segura evitando `NotSupportedError` quando uma
 * automação anterior ainda está ativa no mesmo `GainNode`.
 * @param {AudioParam} gainParam - Parâmetro `gain` do `GainNode`.
 * @param {number} now - `audioCtx.currentTime` atual.
 * @param {number} durationSec - Duração da transição em segundos.
 * @param {number} targetValue - Ganho final desejado (ex.: 0.0 ou 1.0).
 * @param {boolean} isFadeIn - `true` para curva `sin` (entrada), `false` para `cos` (saída).
 * @param {number} samples - Quantidade de pontos da curva.
 */
export function scheduleSafeCurve(
  gainParam,
  now,
  durationSec,
  targetValue,
  isFadeIn,
  samples = 64
) {
  const safeDuration = Math.max(0.02, Number(durationSec) || 0.02);

  cancelAutomationSafely(gainParam, now);

  const startVal = gainParam.value;
  if (Math.abs(targetValue - startVal) < 0.0005) {
    gainParam.setValueAtTime(targetValue, now);
    return;
  }

  const curve = new Float32Array(samples);
  for (let i = 0; i < samples; i += 1) {
    const t = i / (samples - 1);
    const factor = isFadeIn ? Math.sin(t * 0.5 * Math.PI) : 1 - Math.cos(t * 0.5 * Math.PI);
    curve[i] = startVal + (targetValue - startVal) * factor;
  }

  try {
    gainParam.setValueCurveAtTime(curve, now, safeDuration);
  } catch {
    gainParam.cancelScheduledValues(now);
    gainParam.setValueAtTime(startVal, now);
    gainParam.linearRampToValueAtTime(targetValue, now + safeDuration);
  }
}
