"""Servidor HTTP local descartável para ouvir o mini-kit real no harness do Audio Spike.

Serve `index.html`, `spike-engine.js` e `dsp-validator.js` diretamente de
`spikes/audio-spike/` (somente leitura) e redireciona `/fixtures/*.ogg` para os
arquivos reais processados em `C:\\Audio\\warden-poc-kit\\processed\\`, com suporte a
HTTP Range Requests (`206 Partial Content`) para streaming de `<audio>`.
"""

from __future__ import annotations

import argparse
import re
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SPIKE_DIR = REPO_ROOT / "spikes" / "audio-spike"
DEFAULT_PROCESSED_DIR = Path(r"C:\Audio\warden-poc-kit\processed")
DEFAULT_LOOP_TEST_DIR = Path(r"C:\Audio\warden-poc-kit\loop-test")


def build_fixture_map(processed_dir: Path, loop_test_dir: Path) -> dict[str, Path]:
    """Mapeia os nomes de fixtures esperados pelo `spike-engine.js` para os OGGs reais."""
    amb_default = processed_dir / "ambience" / "01_machine_hum_3_wav.ogg"
    amb_looped = loop_test_dir / "looped_01_machine_hum_3_wav.ogg"
    elem_default = processed_dir / "elements" / "01_radio_static_noise_2_loop.ogg"
    elem_looped = loop_test_dir / "looped_01_radio_static_noise_2_loop.ogg"

    return {
        "/fixtures/music_a.ogg": processed_dir / "music" / "01_drone_space_wind_scifi_wav.ogg",
        "/fixtures/music_b.ogg": processed_dir / "music" / "02_scaryscape_voicestringcalling_wav.ogg",
        # `ambience_a` usa o loop tratado (se disponível) e `ambience_b` mantém o processado bruto
        "/fixtures/ambience_a.ogg": amb_looped if amb_looped.exists() else amb_default,
        "/fixtures/ambience_b.ogg": amb_default,
        "/fixtures/element_loop.ogg": elem_looped if elem_looped.exists() else elem_default,
        "/fixtures/layer_loop.ogg": processed_dir / "layers" / "01_apollo_16.ogg",
        "/fixtures/sfx_ping.ogg": processed_dir / "sfx" / "02_door_slam_2_wav.ogg",
    }


class SpikeAudioHandler(BaseHTTPRequestHandler):
    """Handler HTTP estático com mapeamento virtual de `/fixtures/*.ogg` e Range Requests."""

    def __init__(
        self,
        *args: object,
        spike_dir: Path,
        fixture_map: dict[str, Path],
        **kwargs: object,
    ) -> None:
        """Armazena os diretórios de spike e o mapa de áudio real por requisição."""
        self.spike_dir = spike_dir
        self.fixture_map = fixture_map
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]

    def do_GET(self) -> None:
        """Atende arquivos HTML/JS do spike e streams OGG reais via Range Requests."""
        clean_path = self.path.split("?", 1)[0]
        if clean_path == "/":
            clean_path = "/index.html"

        if clean_path in self.fixture_map:
            audio_file = self.fixture_map[clean_path]
            self._serve_file(audio_file, "audio/ogg")
            return

        rel = clean_path.lstrip("/")
        candidate = (self.spike_dir / rel).resolve()
        if not candidate.is_relative_to(self.spike_dir.resolve()) or not candidate.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Arquivo não encontrado")
            return

        content_type = "text/html; charset=utf-8"
        if candidate.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"
        elif candidate.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        self._serve_file(candidate, content_type)

    def _serve_file(self, file_path: Path, content_type: str) -> None:
        """Entrega arquivo completo (200) ou parcial (206) conforme header `Range`."""
        if not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, f"Áudio ausente: {file_path}")
            return

        total_size = file_path.stat().st_size
        range_header = self.headers.get("Range")

        if range_header:
            match = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
            if not match:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return
            start_str, end_str = match.groups()
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else total_size - 1
            end = min(end, total_size - 1)
            if start > end or start >= total_size:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return
            length = end - start + 1

            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", content_type)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{total_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with file_path.open("rb") as fp:
                fp.seek(start)
                self.wfile.write(fp.read(length))
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(total_size))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with file_path.open("rb") as fp:
            while chunk := fp.read(65536):
                self.wfile.write(chunk)


def parse_args() -> argparse.Namespace:
    """Interpreta porta e diretórios para o servidor de escuta do mini-kit."""
    parser = argparse.ArgumentParser(
        description="Serve o spike de áudio usando os OGGs reais da POC 3."
    )
    parser.add_argument("--port", type=int, default=8422, help="Porta local (padrão: 8422).")
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=DEFAULT_PROCESSED_DIR,
        help="Pasta dos OGGs processados.",
    )
    parser.add_argument(
        "--loop-test-dir",
        type=Path,
        default=DEFAULT_LOOP_TEST_DIR,
        help="Pasta opcional com loops crossfadados.",
    )
    return parser.parse_args()


def main() -> None:
    """Inicia o servidor HTTP local em 127.0.0.1 até Ctrl+C."""
    args = parse_args()
    fixture_map = build_fixture_map(args.processed_dir, args.loop_test_dir)
    handler = partial(SpikeAudioHandler, spike_dir=SPIKE_DIR, fixture_map=fixture_map)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"Servidor POC 3 ativo em http://127.0.0.1:{args.port}/")
    print("Mapeamento de áudio real:")
    for route, target in fixture_map.items():
        print(f"  {route} -> {target}")
    print("\nPressione Ctrl+C para encerrar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
