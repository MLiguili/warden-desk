"""Inspeciona tecnicamente os arquivos OGG Opus gerados pelo `scripts/prepare_audio.py`.

Mede para cada arquivo do mini-kit (raw vs. processed):
- Codec, sample rate, canais, duração, tamanho bruto vs. processado e RAM decodificada (float32).
- Loudness integrado real (LUFS) e True Peak antes e depois via FFmpeg `loudnorm`.
- Silêncio residual nas pontas via FFmpeg `silencedetect`.
- Análise de emenda de loop (salto PCM na fronteira final->inicial vs. salto interno natural),
  comparando também com uma variante gerada com crossfade tail-to-head em `loop-test/`.
"""

from __future__ import annotations

import json
import math
import re
import struct
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

RAW_DIR = Path(r"C:\Audio\warden-poc-kit\raw")
PROCESSED_DIR = Path(r"C:\Audio\warden-poc-kit\processed")
LOOP_TEST_DIR = Path(r"C:\Audio\warden-poc-kit\loop-test")


@dataclass
class LoudnessStats:
    """Métricas medidas pelo filtro FFmpeg loudnorm (pass-1)."""

    integrated_lufs: float | None
    true_peak_dbtp: float | None
    lra: float | None


@dataclass
class LoopSeamReport:
    """Resultado da inspeção PCM de emenda na repetição de um loop."""

    file_name: str
    duration_sec: float
    leading_silence_sec: float
    trailing_silence_sec: float
    internal_max_delta: float
    seam_max_delta: float
    seam_ratio: float
    seam_rms_db: float
    has_click_risk: bool


def probe_stream(audio_path: Path) -> dict[str, Any]:
    """Lê codec, sample rate, canais, duração e tamanho via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=codec_name,sample_rate,channels:format=duration,size",
        "-of",
        "json",
        str(audio_path),
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    payload = json.loads(res.stdout)
    stream = payload["streams"][0]
    fmt = payload["format"]
    return {
        "codec": stream["codec_name"],
        "sample_rate": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "duration_sec": round(float(fmt["duration"]), 3),
        "size_bytes": int(fmt["size"]),
    }


def measure_loudness(audio_path: Path, target_lufs: float = -16.0) -> LoudnessStats:
    """Mede LUFS integrado, True Peak e LRA reais com FFmpeg loudnorm."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        str(audio_path),
        "-af",
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not match:
        return LoudnessStats(None, None, None)
    data = json.loads(match.group(0))

    def to_float(val: str) -> float | None:
        try:
            f = float(val)
            return None if math.isinf(f) or math.isnan(f) else round(f, 2)
        except (ValueError, TypeError):
            return None

    return LoudnessStats(
        integrated_lufs=to_float(data.get("input_i", "")),
        true_peak_dbtp=to_float(data.get("input_tp", "")),
        lra=to_float(data.get("input_lra", "")),
    )


def detect_edge_silences(audio_path: Path, duration_sec: float) -> tuple[float, float]:
    """Detecta silêncio (< -50 dB) no início e no fim do arquivo via FFmpeg silencedetect."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        str(audio_path),
        "-af",
        "silencedetect=noise=-50dB:d=0.01",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", res.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", res.stderr)]

    leading = 0.0
    if starts and starts[0] <= 0.02 and ends:
        leading = round(ends[0], 4)

    trailing = 0.0
    if starts and (not ends or starts[-1] > ends[-1]):
        trailing = round(max(0.0, duration_sec - starts[-1]), 4)
    elif ends and abs(ends[-1] - duration_sec) <= 0.03 and len(starts) >= len(ends):
        trailing = round(max(0.0, ends[-1] - starts[-1]), 4)

    return leading, trailing


def decode_mono_pcm_f32(audio_path: Path, sample_rate: int = 48000) -> list[float]:
    """Decodifica o arquivo de áudio para lista float32 mono em 48 kHz usando FFmpeg."""
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(audio_path),
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-f",
        "f32le",
        "-",
    ]
    res = subprocess.run(cmd, check=True, capture_output=True)
    raw = res.stdout
    count = len(raw) // 4
    return list(struct.unpack(f"<{count}f", raw[: count * 4]))


def analyze_loop_seam(audio_path: Path, sample_rate: int = 48000) -> LoopSeamReport:
    """Analisa a continuidade PCM na fronteira fim -> início de um loop."""
    info = probe_stream(audio_path)
    leading, trailing = detect_edge_silences(audio_path, info["duration_sec"])
    samples = decode_mono_pcm_f32(audio_path, sample_rate=sample_rate)
    n = len(samples)

    # Referência interna (entre 0.5 s e 1.5 s)
    i_start = min(n - 2, int(sample_rate * 0.5))
    i_end = min(n - 1, int(sample_rate * 1.5))
    internal_max_delta = 0.0
    for i in range(max(1, i_start), i_end):
        d = abs(samples[i] - samples[i - 1])
        if d > internal_max_delta:
            internal_max_delta = d

    # Fronteira de repetição: últimos 16 samples concatenados aos primeiros 16 samples
    seam_window = samples[-16:] + samples[:16]
    seam_max_delta = 0.0
    for i in range(1, len(seam_window)):
        d = abs(seam_window[i] - seam_window[i - 1])
        if d > seam_max_delta:
            seam_max_delta = d

    rms_slice = samples[-240:] + samples[:240]
    rms = math.sqrt(sum(v * v for v in rms_slice) / max(1, len(rms_slice)))
    seam_rms_db = round(20.0 * math.log10(max(rms, 1e-9)), 2)

    ratio = seam_max_delta / max(internal_max_delta, 1e-6)
    has_click_risk = (
        leading > 0.02
        or trailing > 0.02
        or seam_rms_db < -45.0
        or (seam_max_delta > internal_max_delta * 2.5 and seam_max_delta >= 0.05)
    )
    return LoopSeamReport(
        file_name=audio_path.name,
        duration_sec=info["duration_sec"],
        leading_silence_sec=leading,
        trailing_silence_sec=trailing,
        internal_max_delta=round(internal_max_delta, 5),
        seam_max_delta=round(seam_max_delta, 5),
        seam_ratio=round(ratio, 2),
        seam_rms_db=seam_rms_db,
        has_click_risk=has_click_risk,
    )


def create_tail_to_head_loop(
    source_ogg: Path,
    dest_ogg: Path,
    crossfade_sec: float = 2.0,
) -> Path:
    """Apara silêncios externos (-55 dB) em WAV PCM e aplica crossfade tail-to-head."""
    dest_ogg.parent.mkdir(parents=True, exist_ok=True)
    trimmed_wav = dest_ogg.with_suffix(".trimmed.wav")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(source_ogg),
            "-af",
            (
                "silenceremove=start_periods=1:start_threshold=-55dB,"
                "areverse,"
                "silenceremove=start_periods=1:start_threshold=-55dB,"
                "areverse"
            ),
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            str(trimmed_wav),
        ],
        check=True,
    )
    t_info = probe_stream(trimmed_wav)
    t_dur = t_info["duration_sec"]
    # Garante margem mínima para evitar que arredondamento de float torne tail < crossfade_sec
    body_end = max(1.0, round(t_dur - crossfade_sec - 0.05, 3))
    filter_complex = (
        "[1:a]asetpts=PTS-STARTPTS[tail];"
        "[0:a]asetpts=PTS-STARTPTS[body];"
        f"[tail][body]acrossfade=d={crossfade_sec:.3f}:c1=tri:c2=tri[loop]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            "0",
            "-t",
            f"{body_end:.3f}",
            "-i",
            str(trimmed_wav),
            "-ss",
            f"{body_end:.3f}",
            "-i",
            str(trimmed_wav),
            "-filter_complex",
            filter_complex,
            "-map",
            "[loop]",
            "-ar",
            "48000",
            "-c:a",
            "libopus",
            "-b:a",
            "128k",
            str(dest_ogg),
        ],
        check=True,
    )
    trimmed_wav.unlink(missing_ok=True)
    return dest_ogg


def main() -> None:
    """Executa a inspeção completa do mini-kit real e imprime o relatório JSON."""
    meta_list = json.loads((RAW_DIR / "sources_metadata.json").read_text(encoding="utf-8"))
    assets_report: list[dict[str, Any]] = []

    for meta in meta_list:
        raw_path = RAW_DIR / meta["local_file"]
        proc_rel = Path(meta["local_file"]).with_suffix(".ogg")
        proc_path = PROCESSED_DIR / proc_rel

        target_lufs = -14.0 if meta["category"] in {"sfx", "stinger"} else -16.0
        raw_loud = measure_loudness(raw_path, target_lufs=target_lufs)
        proc_info = probe_stream(proc_path)
        proc_loud = measure_loudness(proc_path, target_lufs=target_lufs)
        leading, trailing = detect_edge_silences(proc_path, proc_info["duration_sec"])

        decoded_ram_mb = round(
            (proc_info["duration_sec"] * proc_info["sample_rate"] * proc_info["channels"] * 4)
            / (1024 * 1024),
            2,
        )
        savings_pct = round(
            (1.0 - (proc_info["size_bytes"] / max(1, meta["size_bytes"]))) * 100.0,
            1,
        )
        assets_report.append(
            {
                "category": meta["category"],
                "raw_file": meta["local_file"],
                "processed_file": proc_rel.as_posix(),
                "raw_bytes": meta["size_bytes"],
                "processed_bytes": proc_info["size_bytes"],
                "disk_savings_pct": savings_pct,
                "sample_rate": proc_info["sample_rate"],
                "codec": proc_info["codec"],
                "duration_sec": proc_info["duration_sec"],
                "decoded_ram_mb": decoded_ram_mb,
                "target_lufs": target_lufs,
                "raw_lufs": raw_loud.integrated_lufs,
                "raw_tp": raw_loud.true_peak_dbtp,
                "proc_lufs": proc_loud.integrated_lufs,
                "proc_tp": proc_loud.true_peak_dbtp,
                "leading_silence_sec": leading,
                "trailing_silence_sec": trailing,
            }
        )

    # Teste de emenda de loop nos contínuos (ambience + element)
    loop_reports: list[dict[str, Any]] = []
    for rel in [
        Path("ambience/01_machine_hum_3_wav.ogg"),
        Path("elements/01_radio_static_noise_2_loop.ogg"),
    ]:
        proc_file = PROCESSED_DIR / rel
        before = analyze_loop_seam(proc_file)
        loop_fixed = create_tail_to_head_loop(proc_file, LOOP_TEST_DIR / f"looped_{proc_file.name}", 2.0)
        after = analyze_loop_seam(loop_fixed)
        loop_reports.append(
            {
                "asset": rel.as_posix(),
                "before_crossfade": asdict(before),
                "after_tail_to_head_2s": asdict(after),
            }
        )

    report = {"assets": assets_report, "loop_seam_tests": loop_reports}
    out_json = PROCESSED_DIR / "poc_inspection_report.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
