"""Servidor HTTP local descartável para a POC 4 — Combate Adaptativo (Issue #11).

Lê `C:\\Audio\\warden-kit-m0\\processed\\library.yaml` em modo somente leitura e expõe:
- `GET /` -> `combat_poc.html`
- `GET /combat_poc_engine.js` -> motor Web Audio comparativo da POC
- `GET /api/poc-catalog` -> catálogo JSON estruturado por zonas, camadas, elementos e stingers
- `GET /kit/<rel_path>` -> entrega arquivos OGG reais com suporte a HTTP Range Requests (206)
"""

from __future__ import annotations

import argparse
import json
import re
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import yaml

POC_DIR = Path(__file__).resolve().parent
DEFAULT_KIT_DIR = Path(r"C:\Audio\warden-kit-m0\processed")


class CombatPocCatalog:
    """Carrega e organiza os assets reais do `library.yaml` para a POC de Combate."""

    def __init__(self, kit_dir: Path) -> None:
        """Inicializa o leitor apontando para a pasta processada do kit M0."""
        self.kit_dir = kit_dir.resolve()
        self.manifest_path = self.kit_dir / "library.yaml"

    def load(self) -> dict[str, Any]:
        """Lê `library.yaml`, valida arquivos no disco e agrupa para o harness."""
        if not self.manifest_path.is_file():
            raise FileNotFoundError(f"Manifesto não encontrado em {self.manifest_path}")

        raw = yaml.safe_load(self.manifest_path.read_text(encoding="utf-8")) or {}
        zones_meta = raw.get("zones") or []
        assets_raw = raw.get("assets") or []

        music_by_zone: dict[str, list[dict[str, Any]]] = {
            z["id"]: [] for z in zones_meta if "id" in z
        }
        layers: list[dict[str, Any]] = []
        elements: list[dict[str, Any]] = []
        stingers: list[dict[str, Any]] = []

        for item in assets_raw:
            rel_file = str(item.get("file") or "")
            disk_path = (self.kit_dir / rel_file).resolve()
            if not disk_path.is_relative_to(self.kit_dir) or not disk_path.is_file():
                continue

            entry = {
                "id": item.get("id"),
                "title": item.get("title"),
                "file": rel_file,
                "url": f"/kit/{rel_file}",
                "type": item.get("type"),
                "zone_id": item.get("zone_id"),
                "duration_sec": item.get("duration_sec"),
                "gain_db": item.get("gain_db", 0.0),
                "author": (item.get("credit") or {}).get("author", ""),
                "license": (item.get("credit") or {}).get("license", ""),
            }
            atype = entry["type"]
            if atype == "music":
                zid = entry["zone_id"] or "paranoia"
                music_by_zone.setdefault(zid, []).append(entry)
            elif atype == "layer":
                layers.append(entry)
            elif atype == "element":
                elements.append(entry)
            elif atype == "stinger":
                stingers.append(entry)

        return {
            "kit_dir": str(self.kit_dir),
            "zones": zones_meta,
            "music_by_zone": music_by_zone,
            "layers": layers,
            "elements": elements,
            "stingers": stingers,
        }


class CombatPocHandler(BaseHTTPRequestHandler):
    """Handler HTTP para a interface de escuta A/B e streaming seguro do kit M0."""

    def __init__(
        self,
        *args: object,
        poc_dir: Path,
        kit_dir: Path,
        catalog_loader: CombatPocCatalog,
        **kwargs: object,
    ) -> None:
        """Recebe caminhos base e o leitor de catálogo da POC."""
        self.poc_dir = poc_dir.resolve()
        self.kit_dir = kit_dir.resolve()
        self.catalog_loader = catalog_loader
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]

    def do_GET(self) -> None:
        """Despacha HTML/JS da POC, JSON do catálogo ou arquivos OGG do kit M0."""
        clean_path = self.path.split("?", 1)[0]
        if clean_path in {"/", "/index.html", "/combat_poc.html"}:
            self._serve_file(self.poc_dir / "combat_poc.html", "text/html; charset=utf-8")
            return
        if clean_path == "/combat_poc_engine.js":
            self._serve_file(
                self.poc_dir / "combat_poc_engine.js",
                "application/javascript; charset=utf-8",
            )
            return
        if clean_path == "/api/poc-catalog":
            try:
                payload = json.dumps(self.catalog_loader.load(), ensure_ascii=False).encode("utf-8")
            except FileNotFoundError as exc:
                self.send_error(HTTPStatus.NOT_FOUND, str(exc))
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
            return
        if clean_path.startswith("/kit/"):
            rel = clean_path[len("/kit/") :]
            target = (self.kit_dir / rel).resolve()
            if not target.is_relative_to(self.kit_dir) or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Asset não encontrado ou caminho inválido")
                return
            self._serve_file(target, "audio/ogg")
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Rota não encontrada")

    def _serve_file(self, file_path: Path, content_type: str) -> None:
        """Entrega arquivo completo (200) ou parcial (206) com `Accept-Ranges: bytes`."""
        if not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, f"Arquivo ausente: {file_path.name}")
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
    """Interpreta porta e diretório do kit M0 para o servidor da POC 4."""
    parser = argparse.ArgumentParser(
        description="Mini-harness auditivo da POC 4 (Modo Combate Adaptativo — Issue #11)."
    )
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host de bind (padrão: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8423, help="Porta HTTP local (padrão: 8423).")
    parser.add_argument(
        "--kit-dir",
        type=Path,
        default=DEFAULT_KIT_DIR,
        help=r"Diretório processado do kit M0 (padrão: C:\Audio\warden-kit-m0\processed).",
    )
    return parser.parse_args()


def main() -> None:
    """Inicia o servidor local da POC 4 em `http://127.0.0.1:<port>/`."""
    args = parse_args()
    catalog = CombatPocCatalog(args.kit_dir)
    handler = partial(
        CombatPocHandler,
        poc_dir=POC_DIR,
        kit_dir=args.kit_dir,
        catalog_loader=catalog,
    )
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"POC 4 (Combate Adaptativo) ativa em http://{args.host}:{args.port}/")
    print(f"Lendo kit real em: {args.kit_dir}")
    print("Pressione Ctrl+C para encerrar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor POC 4...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
