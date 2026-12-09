/**
 * Validador DSP automatizado para o Spike Técnico de Áudio (A5).
 * Usa OfflineAudioContext do próprio Chromium para analisar os samples PCM
 * reais gerados pelo grafo Web Audio em H1, H2, H4 e H5.
 */
import { buildEqualPowerCurves } from "./spike-engine.js";

/**
 * Calcula RMS de uma fatia de samples em dBFS.
 * @param {Float32Array} data - Canal de áudio PCM.
 * @param {number} start - Índice inicial.
 * @param {number} end - Índice final (exclusivo).
 * @returns {number} Nível RMS em dBFS.
 */
function rmsDb(data, start, end) {
  let sumSq = 0;
  const count = Math.max(1, end - start);
  for (let i = start; i < end; i += 1) {
    sumSq += data[i] * data[i];
  }
  const rms = Math.sqrt(sumSq / count);
  return 20 * Math.log10(Math.max(rms, 1e-9));
}

/**
 * Mede o maior salto entre amostras consecutivas em um intervalo (detector de clique).
 * @param {Float32Array} data - Canal de áudio PCM.
 * @param {number} start - Índice inicial.
 * @param {number} end - Índice final.
 * @returns {number} Maior |s[i] - s[i-1]| no intervalo.
 */
function maxSampleDelta(data, start, end) {
  let maxDelta = 0;
  for (let i = Math.max(1, start); i < Math.min(data.length, end); i += 1) {
    const d = Math.abs(data[i] - data[i - 1]);
    if (d > maxDelta) maxDelta = d;
  }
  return maxDelta;
}

/**
 * Carrega e decodifica um arquivo OGG Opus da pasta fixtures/.
 * @param {BaseAudioContext} ctx - Contexto de decodificação.
 * @param {string} filename - Nome do arquivo em ./fixtures/.
 * @returns {Promise<AudioBuffer>}
 */
async function loadFixture(ctx, filename) {
  const res = await fetch(`./fixtures/${filename}`);
  const arr = await res.arrayBuffer();
  return ctx.decodeAudioData(arr);
}

/**
 * Executa validação DSP objetiva de H1, H2, H4 e H5 no OfflineAudioContext.
 * @param {(msg: string) => void} log - Função de log.
 * @returns {Promise<Record<string, object>>}
 */
export async function runDspValidationSuite(log) {
  const sr = 48000;
  const results = {};

  log("=== INICIANDO VALIDAÇÃO DSP (OfflineAudioContext 48kHz) ===");

  // ---------------------------------------------------------------------------
  // H1: Crossfade Equal-Power (3.0 s) entre music_a e music_b
  // ---------------------------------------------------------------------------
  {
    const duration = 5.0;
    const offline = new OfflineAudioContext(2, sr * duration, sr);
    const [bufA, bufB] = await Promise.all([
      loadFixture(offline, "music_a.ogg"),
      loadFixture(offline, "music_b.ogg"),
    ]);

    const srcA = offline.createBufferSource();
    const srcB = offline.createBufferSource();
    srcA.buffer = bufA;
    srcB.buffer = bufB;

    const gainA = offline.createGain();
    const gainB = offline.createGain();
    const { fadeOut, fadeIn } = buildEqualPowerCurves(64);
    gainA.gain.setValueAtTime(1.0, 0);
    gainB.gain.setValueAtTime(0.0, 0);
    gainA.gain.setValueCurveAtTime(fadeOut, 1.0, 3.0);
    gainB.gain.setValueCurveAtTime(fadeIn, 1.0, 3.0);

    srcA.connect(gainA).connect(offline.destination);
    srcB.connect(gainB).connect(offline.destination);
    srcA.start(0);
    srcB.start(1.0);

    const rendered = await offline.startRendering();
    const ch0 = rendered.getChannelData(0);

    const rmsBefore = rmsDb(ch0, Math.floor(sr * 0.2), Math.floor(sr * 0.8));
    const rmsMid = rmsDb(ch0, Math.floor(sr * 2.2), Math.floor(sr * 2.8)); // ponto médio do crossfade (t=2.5s)
    const rmsAfter = rmsDb(ch0, Math.floor(sr * 4.2), Math.floor(sr * 4.8));
    const dipDb = rmsMid - Math.min(rmsBefore, rmsAfter);
    const pass = Math.abs(dipDb) <= 1.5 && rmsMid > -30;

    results.H1 = {
      pass,
      rmsBeforeDb: Number(rmsBefore.toFixed(2)),
      rmsMidDb: Number(rmsMid.toFixed(2)),
      rmsAfterDb: Number(rmsAfter.toFixed(2)),
      midDipDb: Number(dipDb.toFixed(2)),
    };
    log(
      `[DSP H1] ${pass ? "PASS" : "FAIL"} | RMS antes=${rmsBefore.toFixed(2)} dB, meio=${rmsMid.toFixed(2)} dB, depois=${rmsAfter.toFixed(2)} dB (variação=${dipDb.toFixed(2)} dB)`
    );
  }

  // ---------------------------------------------------------------------------
  // H2: Loop sem emenda (10 repetições de ambience_a.ogg = 40 s)
  // ---------------------------------------------------------------------------
  {
    const probeCtx = new OfflineAudioContext(2, sr, sr);
    const ambBuf = await loadFixture(probeCtx, "ambience_a.ogg");
    const loopDur = ambBuf.duration;
    const totalDur = Math.ceil(loopDur * 10);

    const offline = new OfflineAudioContext(2, Math.floor(sr * totalDur), sr);
    const src = offline.createBufferSource();
    src.buffer = ambBuf;
    src.loop = true;
    src.connect(offline.destination);
    src.start(0);

    const rendered = await offline.startRendering();
    const ch0 = rendered.getChannelData(0);

    // Salto máximo no interior do loop (referência normal da onda)
    const internalDelta = maxSampleDelta(ch0, Math.floor(sr * 0.5), Math.floor(sr * 1.5));

    // Inspeciona as 9 fronteiras de virada entre os 10 ciclos
    let worstSeamDelta = 0;
    let silentSeams = 0;
    for (let rep = 1; rep < 10; rep += 1) {
      const boundarySample = Math.round(rep * loopDur * sr);
      const seamDelta = maxSampleDelta(ch0, boundarySample - 16, boundarySample + 16);
      if (seamDelta > worstSeamDelta) worstSeamDelta = seamDelta;
      const seamRms = rmsDb(ch0, boundarySample - 240, boundarySample + 240);
      if (seamRms < -45) silentSeams += 1;
    }

    // Sem clique se o salto na emenda for <= 2.5x o salto interno natural (ou < 0.05 absoluto)
    const pass = silentSeams === 0 && (worstSeamDelta <= internalDelta * 2.5 || worstSeamDelta < 0.05);
    results.H2 = {
      pass,
      loopDurationSec: Number(loopDur.toFixed(4)),
      internalDelta: Number(internalDelta.toFixed(5)),
      worstSeamDelta: Number(worstSeamDelta.toFixed(5)),
      silentSeams,
    };
    log(
      `[DSP H2] ${pass ? "PASS" : "FAIL"} | 10 ciclos (${loopDur.toFixed(3)}s) | delta interno=${internalDelta.toFixed(5)} vs pior emenda=${worstSeamDelta.toFixed(5)} | gaps=${silentSeams}`
    );
  }

  // ---------------------------------------------------------------------------
  // H4: Polifonia (2 músicas + 2 ambientes + 5 elementos + 4 camadas + 8 SFX = 21 vozes)
  // ---------------------------------------------------------------------------
  {
    const duration = 2.0;
    const offline = new OfflineAudioContext(2, sr * duration, sr);
    const [mA, mB, aA, aB, el, ly, sfx] = await Promise.all([
      loadFixture(offline, "music_a.ogg"),
      loadFixture(offline, "music_b.ogg"),
      loadFixture(offline, "ambience_a.ogg"),
      loadFixture(offline, "ambience_b.ogg"),
      loadFixture(offline, "element_loop.ogg"),
      loadFixture(offline, "layer_loop.ogg"),
      loadFixture(offline, "sfx_ping.ogg"),
    ]);

    const limiter = offline.createDynamicsCompressor();
    limiter.threshold.value = -3;
    limiter.knee.value = 6;
    limiter.ratio.value = 12;
    limiter.attack.value = 0.003;
    limiter.release.value = 0.1;
    limiter.connect(offline.destination);

    const addVoice = (buf, vol, startSec = 0, loop = true) => {
      const s = offline.createBufferSource();
      const g = offline.createGain();
      s.buffer = buf;
      s.loop = loop;
      g.gain.value = vol;
      s.connect(g).connect(limiter);
      s.start(startSec);
    };

    addVoice(mA, 0.35);
    addVoice(mB, 0.35);
    addVoice(aA, 0.25);
    addVoice(aB, 0.25);
    for (let i = 0; i < 5; i += 1) addVoice(el, 0.12);
    for (let i = 0; i < 4; i += 1) addVoice(ly, 0.1);
    for (let i = 0; i < 8; i += 1) addVoice(sfx, 0.35, 0.2 + i * 0.05, false);

    const rendered = await offline.startRendering();
    const ch0 = rendered.getChannelData(0);

    let peak = 0;
    let clippedSamples = 0;
    let nanSamples = 0;
    for (let i = 0; i < ch0.length; i += 1) {
      const v = ch0[i];
      if (!Number.isFinite(v)) {
        nanSamples += 1;
        continue;
      }
      const absV = Math.abs(v);
      if (absV > peak) peak = absV;
      if (absV >= 0.999) clippedSamples += 1;
    }

    const pass = nanSamples === 0 && clippedSamples === 0 && peak > 0.1;
    results.H4 = {
      pass,
      voices: 21,
      peak: Number(peak.toFixed(4)),
      clippedSamples,
      nanSamples,
    };
    log(
      `[DSP H4] ${pass ? "PASS" : "FAIL"} | 21 vozes | pico=${peak.toFixed(4)} | samples clipados=${clippedSamples} | NaN=${nanSamples}`
    );
  }

  // ---------------------------------------------------------------------------
  // H5: Panic Mute (<= 100 ms) e Retomada (fade-in 1.0 s)
  // ---------------------------------------------------------------------------
  {
    const duration = 3.0;
    const offline = new OfflineAudioContext(2, sr * duration, sr);
    const osc = offline.createOscillator();
    osc.frequency.value = 220;
    const panicGain = offline.createGain();
    panicGain.gain.setValueAtTime(0.8, 0);
    // Mute em t = 0.5 s
    panicGain.gain.setTargetAtTime(0.0, 0.5, 0.015);
    // Retomada em t = 1.5 s com fade-in linear de 1.0 s (até t = 2.5 s)
    panicGain.gain.setValueAtTime(0.0, 1.5);
    panicGain.gain.linearRampToValueAtTime(0.8, 2.5);

    osc.connect(panicGain).connect(offline.destination);
    osc.start(0);

    const rendered = await offline.startRendering();
    const ch0 = rendered.getChannelData(0);

    // Mede em quantos ms após t=0.5s o RMS em janelas de 5 ms cai abaixo de -40 dB
    const windowSamples = Math.floor(sr * 0.005);
    let muteTimeMs = -1;
    for (let ms = 0; ms <= 200; ms += 5) {
      const idx = Math.floor((0.5 + ms / 1000) * sr);
      if (rmsDb(ch0, idx, idx + windowSamples) <= -40) {
        muteTimeMs = ms;
        break;
      }
    }

    const rmsMidResume = rmsDb(ch0, Math.floor(sr * 1.95), Math.floor(sr * 2.05));
    const rmsAfterResume = rmsDb(ch0, Math.floor(sr * 2.6), Math.floor(sr * 2.9));
    const pass = muteTimeMs >= 0 && muteTimeMs <= 100 && rmsAfterResume > rmsMidResume + 3;

    results.H5 = {
      pass,
      muteTimeMs,
      rmsMidResumeDb: Number(rmsMidResume.toFixed(2)),
      rmsAfterResumeDb: Number(rmsAfterResume.toFixed(2)),
    };
    log(
      `[DSP H5] ${pass ? "PASS" : "FAIL"} | tempo até silêncio (-40dB)=${muteTimeMs} ms (meta <= 100ms) | retomada meio=${rmsMidResume.toFixed(2)} dB -> final=${rmsAfterResume.toFixed(2)} dB`
    );
  }

  log("=== VALIDAÇÃO DSP CONCLUÍDA ===");
  return results;
}
