"""Testes automatizados do Modo Silêncio real (Issue #14) no motor Web Audio."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


def test_ambience_mixer_silence_mode_controls_only_intensity_gain() -> None:
    """Garante que `silence` zera apenas Som Base + Elementos sem afetar `ambienceBus`."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("Node.js não disponível para executar teste unitário ESM.")

    repo_root = Path(__file__).resolve().parent.parent
    script = """
import assert from "node:assert/strict";
import { AmbienceMixerController } from "./web/js/audio-engine/ambience-mixer.js";
import { perceptualGain } from "./web/js/audio-engine/dsp-utils.js";

function makeFakeParam(initial = 1.0) {
  return {
    value: initial,
    calls: [],
    cancelAndHoldAtTime(t) { this.calls.push(["hold", t]); },
    cancelScheduledValues(t) { this.calls.push(["cancel", t]); },
    setValueAtTime(v, t) { this.value = v; this.calls.push(["value", v, t]); },
    setTargetAtTime(v, t, tau) { this.value = v; this.calls.push(["target", v, t, tau]); },
    setValueCurveAtTime(curve, t, d) {
      this.value = curve[curve.length - 1];
      this.calls.push(["curve", this.value, t, d]);
    },
  };
}

function makeFakeGain(initial = 1.0) {
  return {
    gain: makeFakeParam(initial),
    connectedTo: [],
    connect(dest) { this.connectedTo.push(dest); },
    disconnect() {},
  };
}

const ambienceBus = makeFakeGain(0.8);
const ctx = {
  currentTime: 10.0,
  createGain: () => makeFakeGain(1.0),
};
const bufferCache = {
  getOrDecode: async () => ({}),
  retain() {},
  release() {},
};

const mixer = new AmbienceMixerController({
  ctx,
  ambienceBus,
  bufferCache,
  emit() {},
  getConfig: () => ({ crossfade_seconds: 2.0 }),
});

// 1. intensityGain está conectado em ambienceBus; silenciar não toca em ambienceBus
assert.deepEqual(mixer.intensityGain.connectedTo, [ambienceBus]);
mixer.setMoodSilenced(true);
assert.equal(mixer.moodSilenced, true);
assert.equal(mixer.intensityGain.gain.value, 0.0);
assert.equal(ambienceBus.gain.calls.length, 0);
const lastFadeOut = mixer.intensityGain.gain.calls.at(-1);
assert.equal(lastFadeOut[0], "target");
assert.equal(lastFadeOut[1], 0.0);
assert.ok(lastFadeOut[3] >= 0.4 && lastFadeOut[3] <= 0.6);

// 2. Ajustar intensidade durante silêncio memoriza o valor sem vazar áudio
mixer.setIntensity(0.9);
assert.equal(mixer.desiredIntensity, 0.9);
assert.equal(mixer.intensityGain.gain.value, 0.0);

// 3. Sair do silêncio restaura suavemente para perceptualGain(0.9)
mixer.setMoodSilenced(false);
assert.equal(mixer.moodSilenced, false);
assert.ok(Math.abs(mixer.intensityGain.gain.value - perceptualGain(0.9)) < 1e-6);

// 4. Modo instantâneo (boot/F5 em preset `silence`) aplica setValueAtTime(0.0)
mixer.setMoodSilenced(true, { instant: true });
const lastInstant = mixer.intensityGain.gain.calls.at(-1);
assert.equal(lastInstant[0], "value");
assert.equal(lastInstant[1], 0.0);
console.log("SILENCE_MODE_OK");
"""
    result = subprocess.run(
        [node_bin, "--input-type=module", "-e", script],
        cwd=str(repo_root),
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"STDOUT: {result.stdout}\nSTDERR: {result.stderr}"
    assert "SILENCE_MODE_OK" in result.stdout
