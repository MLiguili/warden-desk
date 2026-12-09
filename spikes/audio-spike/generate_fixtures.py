"""Gerador de fixtures de áudio reais (OGG Opus) para o Spike Técnico (A5).

Usa o FFmpeg local para sintetizar faixas de música, loops de ambiente com
alinhamento de fase (zero-crossing), elementos, camadas e SFX em OGG Opus,
permitindo executar os testes H1–H7 imediatamente antes mesmo da curadoria
final do kit CC.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AudioFixtureSpec:
    """Especificação de um arquivo de áudio sintético para o spike."""

    filename: str
    filter_expr: str
    duration_sec: float
    bitrate: str = "128k"


class SpikeFixtureGenerator:
    """Gera arquivos OGG Opus reais usando FFmpeg para validar o motor Web Audio."""

    def __init__(self, output_dir: Path) -> None:
        """Inicializa o gerador com o diretório de saída das fixtures."""
        self.output_dir = output_dir

    def _build_specs(self) -> list[AudioFixtureSpec]:
        """Define o conjunto mínimo de assets necessários para testar H1–H6."""
        return [
            # H1 / H4: 2 faixas musicais contínuas (drones harmônicos distintos)
            AudioFixtureSpec(
                filename="music_a.ogg",
                filter_expr="aevalsrc='0.25*sin(2*PI*110*t)+0.15*sin(2*PI*165*t)+0.10*sin(2*PI*220*t)':s=48000:c=stereo",
                duration_sec=30.0,
            ),
            AudioFixtureSpec(
                filename="music_b.ogg",
                filter_expr="aevalsrc='0.25*sin(2*PI*130.81*t)+0.15*sin(2*PI*196*t)+0.10*sin(2*PI*261.63*t)':s=48000:c=stereo",
                duration_sec=30.0,
            ),
            # H2 / H4: 2 ambientes em loop (frequências inteiras para ciclo exato sem clique)
            AudioFixtureSpec(
                filename="ambience_a.ogg",
                filter_expr="aevalsrc='0.18*sin(2*PI*60*t)+0.08*sin(2*PI*120*t)':s=48000:c=stereo",
                duration_sec=4.0,
            ),
            AudioFixtureSpec(
                filename="ambience_b.ogg",
                filter_expr="aevalsrc='0.18*sin(2*PI*75*t)+0.08*sin(2*PI*150*t)':s=48000:c=stereo",
                duration_sec=4.0,
            ),
            # H4: Elemento e Camada em loop curto
            AudioFixtureSpec(
                filename="element_loop.ogg",
                filter_expr="aevalsrc='0.10*sin(2*PI*240*t)*sin(2*PI*0.5*t)':s=48000:c=stereo",
                duration_sec=2.0,
            ),
            AudioFixtureSpec(
                filename="layer_loop.ogg",
                filter_expr="aevalsrc='0.08*sin(2*PI*320*t)*sin(2*PI*0.25*t)':s=48000:c=stereo",
                duration_sec=4.0,
            ),
            # H3 / H4: SFX percussivo curto (envelope exponencial)
            AudioFixtureSpec(
                filename="sfx_ping.ogg",
                filter_expr="aevalsrc='0.5*exp(-8*t)*sin(2*PI*880*t)':s=48000:c=stereo",
                duration_sec=0.6,
                bitrate="96k",
            ),
        ]

    def generate_all(self) -> list[Path]:
        """Executa o FFmpeg para gerar todas as fixtures do spike."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        generated: list[Path] = []
        for spec in self._build_specs():
            target = self.output_dir / spec.filename
            cmd = [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"{spec.filter_expr}:d={spec.duration_sec}",
                "-c:a",
                "libopus",
                "-b:a",
                spec.bitrate,
                "-vbr",
                "on",
                str(target),
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            generated.append(target)
        return generated


def main() -> None:
    """Ponto de entrada CLI para gerar as fixtures em spikes/audio-spike/fixtures."""
    fixtures_dir = Path(__file__).resolve().parent / "fixtures"
    generator = SpikeFixtureGenerator(fixtures_dir)
    files = generator.generate_all()
    print(f"Geradas {len(files)} fixtures OGG Opus em {fixtures_dir}:")
    for path in files:
        print(f"  - {path.name} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
