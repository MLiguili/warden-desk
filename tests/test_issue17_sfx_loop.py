"""Testes automatizados do `SfxPoolController` com Loop e eventos (Issue #17)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


def test_sfx_pool_loop_stop_events_and_voice_stealing() -> None:
    """Valida `trigger(..., {loop})`, `stopLoop`, `engine:sfxEnded` e prioridade no stealing."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("Node.js não disponível para executar teste unitário ESM.")

    repo_root = Path(__file__).resolve().parent.parent
    script = """
import assert from "node:assert/strict";
import { SfxPoolController } from "./web/js/audio-engine/sfx-pool.js";

function makeFakeParam(initial = 1.0) {
  return {
    value: initial,
    calls: [],
    cancelAndHoldAtTime(t) { this.calls.push(["hold", t]); },
    cancelScheduledValues(t) { this.calls.push(["cancel", t]); },
    setValueAtTime(v, t) { this.value = v; this.calls.push(["value", v, t]); },
    setTargetAtTime(v, t, tau) { this.value = v; this.calls.push(["target", v, t, tau]); },
    linearRampToValueAtTime(v, t) { this.value = v; this.calls.push(["ramp", v, t]); },
  };
}

const sources = [];
const ctx = {
  currentTime: 5.0,
  baseLatency: 0.01,
  outputLatency: 0.01,
  createGain: () => ({ gain: makeFakeParam(1.0), connect() {}, disconnect() {} }),
  createBufferSource: () => {
    const src = {
      buffer: null,
      loop: false,
      started: false,
      stoppedAt: null,
      onended: null,
      connect() {},
      disconnect() {},
      start() { this.started = true; },
      stop(t) { this.stoppedAt = t; },
    };
    sources.push(src);
    return src;
  },
};

const fakeBuffer = { duration: 2.75 };
const buffers = new Map([["sfx_loop", fakeBuffer], ["sfx_one", { duration: 1.1 }]]);
const bufferCache = {
  get: (id) => buffers.get(id) || null,
  retain() {},
  release() {},
  getOrDecode: async (id) => buffers.get(id),
};

const events = [];
const pool = new SfxPoolController({
  ctx,
  sfxBus: { connect() {} },
  musicDuckGain: { gain: makeFakeParam(1.0) },
  bufferCache,
  emit: (name, detail) => events.push({ name, detail }),
  getConfig: () => ({ stinger_duck_enabled: true }),
});

pool.setLibrary({
  assets: [
    {
      id: "sfx_loop",
      title: "Loop Test",
      type: "sfx",
      available: true,
      duration_sec: 2.75,
      gain_db: 0,
    },
    {
      id: "sfx_one",
      title: "One Shot",
      type: "sfx",
      available: true,
      duration_sec: 1.1,
      gain_db: 0,
    },
  ],
});

// 1. Disparo em modo loop
const resLoop = pool.trigger("sfx_loop", { loop: true });
assert.equal(resLoop.ok, true);
assert.equal(resLoop.loop, true);
assert.equal(resLoop.durationSec, 2.75);
assert.equal(pool.isLooping("sfx_loop"), true);
assert.equal(sources[0].loop, true);
const trigEv = events.find((e) => e.name === "engine:sfxTriggered");
assert.equal(trigEv.detail.durationSec, 2.75);
assert.equal(trigEv.detail.loop, true);
assert.ok(trigEv.detail.voiceId > 0);

// 2. Voice stealing prioriza derrubar one-shot antes de loop ativo
for (let i = 0; i < 8; i += 1) {
  pool.trigger("sfx_one", { loop: false });
}
assert.equal(pool.isLooping("sfx_loop"), true, "Loop ativo não deve ser derrubado por one-shots");

// 3. stopLoop encerra com fade-out curto (~0.15 s) e emite engine:sfxEnded
const stopped = pool.stopLoop("sfx_loop", 0.15);
assert.equal(stopped, true);
assert.equal(pool.isLooping("sfx_loop"), false);
assert.ok(sources[0].stoppedAt !== null && sources[0].stoppedAt > ctx.currentTime);
assert.ok(sources[0].stoppedAt <= ctx.currentTime + 0.25);
const endedEv = events.find((e) => e.name === "engine:sfxEnded" && e.detail.assetId === "sfx_loop");
assert.ok(endedEv, "engine:sfxEnded deveria ter sido emitido ao parar loop");
assert.equal(endedEv.detail.loop, true);

// 4. stopLoop em asset inativo retorna false
assert.equal(pool.stopLoop("sfx_loop"), false);

// 5. One-shot emite engine:sfxEnded quando onended dispara
const oneShotSrc = sources.find((s) => !s.loop);
oneShotSrc.onended();
assert.ok(events.some((e) => e.name === "engine:sfxEnded" && e.detail.assetId === "sfx_one"));

console.log("SFX_LOOP_POOL_OK");
"""
    result = subprocess.run(
        [node_bin, "--input-type=module", "-e", script],
        cwd=str(repo_root),
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"STDOUT: {result.stdout}\nSTDERR: {result.stderr}"
    assert "SFX_LOOP_POOL_OK" in result.stdout
