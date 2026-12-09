/**
 * Utilitários DSP para o motor Web Audio (ADR-003 + proteções de runtime).
 */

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

  if (typeof gainParam.cancelAndHoldAtTime === "function") {
    try {
      gainParam.cancelAndHoldAtTime(now);
    } catch {
      gainParam.cancelScheduledValues(now);
      gainParam.setValueAtTime(gainParam.value, now);
    }
  } else {
    gainParam.cancelScheduledValues(now);
    gainParam.setValueAtTime(gainParam.value, now);
  }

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
