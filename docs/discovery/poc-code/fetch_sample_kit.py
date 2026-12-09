"""Protótipo de curadoria e download de áudio CC0/CC-BY/Domínio Público para o Warden Desk.

Suporta busca sem chave de API via:
- Openverse API (agregador Creative Commons: Freesound, Jamendo, Wikimedia etc.)
- Internet Archive API (ex.: NASA Audio Collection em Domínio Público)

E suporte opcional via variável de ambiente `FREESOUND_API_KEY` para a Freesound API v2
(busca + download de `preview-hq-ogg`).

Todos os arquivos baixados são validados com `ffprobe` e salvos fora do repositório Git,
junto com `sources_metadata.json` contendo título, autor, URL da fonte e licença.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

USER_AGENT = "WardenDeskPOC/1.0 (+local-discovery)"
DEFAULT_RAW_DIR = Path(r"C:\Audio\warden-poc-kit\raw")
AUDIO_EXTENSIONS = {".wav", ".flac", ".ogg", ".opus", ".mp3", ".m4a", ".aac"}


@dataclass
class CandidateTrack:
    """Representa um candidato de áudio retornado por uma API de curadoria."""

    provider: str
    category: str
    title: str
    author: str
    source_url: str
    download_url: str
    license_name: str
    license_url: str
    duration_hint_sec: float | None
    extension_hint: str


@dataclass
class DownloadedAssetMeta:
    """Metadados verificados de um arquivo baixado e validado via ffprobe."""

    category: str
    local_file: str
    provider: str
    title: str
    author: str
    source_url: str
    download_url: str
    license: str
    license_url: str
    codec: str
    sample_rate: int
    channels: int
    duration_sec: float
    size_bytes: int


def slugify_filename(text: str, max_len: int = 48) -> str:
    """Gera um nome de arquivo seguro em ASCII minúsculo."""
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    if not clean:
        clean = "audio_sample"
    return clean[:max_len].strip("_")


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> Any:
    """Executa uma requisição HTTP GET retornando o JSON decodificado."""
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_binary(url: str, dest_path: Path, timeout: int = 45) -> int:
    """Baixa um arquivo binário com User-Agent adequado e retorna o tamanho em bytes."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, dest_path.open("wb") as fp:
        shutil.copyfileobj(resp, fp)
    return dest_path.stat().st_size


def probe_audio(file_path: Path) -> dict[str, Any]:
    """Valida um arquivo de áudio com `ffprobe` e retorna metadados técnicos do stream."""
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe não encontrado no PATH.")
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
        str(file_path),
    ]
    res = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe rejeitou {file_path.name}: {res.stderr.strip()}")
    payload = json.loads(res.stdout or "{}")
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    if not streams:
        raise RuntimeError(f"Nenhum stream de áudio válido em {file_path.name}")
    stream = streams[0]
    duration = float(fmt.get("duration") or 0.0)
    if duration <= 0.05:
        raise RuntimeError(f"Duração inválida ({duration}s) em {file_path.name}")
    return {
        "codec": str(stream.get("codec_name") or "unknown"),
        "sample_rate": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
        "duration_sec": round(duration, 2),
        "size_bytes": int(fmt.get("size") or file_path.stat().st_size),
    }


class OpenverseAudioClient:
    """Cliente leve para busca de áudios CC0 e CC-BY na Openverse API v1."""

    BASE_URL = "https://api.openverse.org/v1/audio/"

    def search(
        self,
        query: str,
        category: str,
        min_duration_sec: float = 0.0,
        max_duration_sec: float = 600.0,
        page_size: int = 15,
    ) -> list[CandidateTrack]:
        """Busca faixas CC0/CC-BY na Openverse API filtrando pela duração desejada."""
        params = urllib.parse.urlencode(
            {
                "q": query,
                "license": "cc0,by",
                "page_size": str(page_size),
            }
        )
        data = http_get_json(f"{self.BASE_URL}?{params}")
        candidates: list[CandidateTrack] = []
        for item in data.get("results", []):
            dur_ms = item.get("duration")
            dur_sec = (float(dur_ms) / 1000.0) if dur_ms else None
            if dur_sec is not None and not (min_duration_sec <= dur_sec <= max_duration_sec):
                continue

            download_url = item.get("url")
            if not download_url:
                continue
            ext = Path(urllib.parse.urlparse(download_url).path).suffix.lower()
            if ext not in AUDIO_EXTENSIONS:
                ext = f".{item.get('filetype', 'mp3').lower().lstrip('.')}"
                if ext not in AUDIO_EXTENSIONS:
                    ext = ".mp3"

            lic_code = str(item.get("license") or "cc-by").upper()
            lic_ver = str(item.get("license_version") or "4.0")
            lic_label = "CC0 1.0" if lic_code == "CC0" else f"CC-{lic_code} {lic_ver}"
            lic_url = str(
                item.get("license_url")
                or (
                    "https://creativecommons.org/publicdomain/zero/1.0/"
                    if lic_code == "CC0"
                    else f"https://creativecommons.org/licenses/{lic_code.lower()}/{lic_ver}/"
                )
            )
            candidates.append(
                CandidateTrack(
                    provider=f"Openverse ({item.get('source', 'web')})",
                    category=category,
                    title=str(item.get("title") or "Untitled Audio").strip(),
                    author=str(item.get("creator") or "Unknown Creator").strip(),
                    source_url=str(item.get("foreign_landing_url") or download_url),
                    download_url=download_url,
                    license_name=lic_label,
                    license_url=lic_url,
                    duration_hint_sec=round(dur_sec, 2) if dur_sec else None,
                    extension_hint=ext,
                )
            )
        return candidates


class InternetArchiveAudioClient:
    """Cliente leve para busca e download na Internet Archive API (ex.: NASA Audio)."""

    SEARCH_URL = "https://archive.org/advancedsearch.php"

    def search_nasa(
        self,
        query: str,
        category: str,
        rows: int = 20,
    ) -> list[CandidateTrack]:
        """Busca áudios na coleção oficial NASA Audio Collection (Domínio Público)."""
        extra = f" AND ({query})" if query.strip() else ""
        lucene = (
            f"mediatype:audio AND collection:nasaaudiocollection "
            f"AND NOT title:Space-to-Grounds{extra}"
        )
        params = urllib.parse.urlencode(
            {
                "q": lucene,
                "fl[]": ["identifier", "title", "creator", "licenseurl"],
                "rows": str(rows),
                "output": "json",
            },
            doseq=True,
        )
        data = http_get_json(f"{self.SEARCH_URL}?{params}")
        docs = (data.get("response") or {}).get("docs") or []
        candidates: list[CandidateTrack] = []
        for doc in docs:
            ident = doc.get("identifier")
            if not ident:
                continue
            meta = http_get_json(f"https://archive.org/metadata/{ident}")
            chosen = self._pick_best_audio_file(meta.get("files") or [])
            if not chosen:
                continue
            fname, ext, dur_sec = chosen
            if dur_sec is None or not (5.0 <= dur_sec <= 180.0):
                continue
            encoded_name = urllib.parse.quote(fname)
            candidates.append(
                CandidateTrack(
                    provider="Internet Archive (NASA Audio Collection)",
                    category=category,
                    title=str(doc.get("title") or ident).strip(),
                    author=str(doc.get("creator") or "NASA").strip(),
                    source_url=f"https://archive.org/details/{ident}",
                    download_url=f"https://archive.org/download/{ident}/{encoded_name}",
                    license_name="Public Domain (NASA)",
                    license_url="https://www.nasa.gov/multimedia/guidelines/index.html",
                    duration_hint_sec=dur_sec,
                    extension_hint=ext,
                )
            )
            if len(candidates) >= 3:
                break
        return candidates

    @staticmethod
    def _pick_best_audio_file(files: list[dict[str, Any]]) -> tuple[str, str, float | None] | None:
        """Seleciona o melhor arquivo de áudio priorizando OGG/FLAC/WAV de tamanho prático."""
        priority = {".ogg": 0, ".opus": 1, ".flac": 2, ".wav": 3, ".mp3": 4}
        ranked: list[tuple[int, str, str, float | None]] = []
        for entry in files:
            name = str(entry.get("name") or "")
            ext = Path(name).suffix.lower()
            if ext not in priority:
                continue
            if "_64kb" in name.lower():
                continue
            dur: float | None = None
            try:
                if entry.get("length") is not None:
                    dur = round(float(entry["length"]), 2)
            except (ValueError, TypeError):
                dur = None
            ranked.append((priority[ext], name, ext, dur))
        if not ranked:
            return None
        ranked.sort(key=lambda item: item[0])
        _, name, ext, dur = ranked[0]
        return name, ext, dur


class FreesoundAudioClient:
    """Cliente opcional para a Freesound API v2 via variável FREESOUND_API_KEY."""

    SEARCH_URL = "https://freesound.org/apiv2/search/text/"

    def __init__(self, api_key: str | None = None) -> None:
        """Inicializa o cliente lendo `FREESOUND_API_KEY` do ambiente se não informada."""
        self.api_key = api_key or os.environ.get("FREESOUND_API_KEY", "").strip()

    @property
    def is_configured(self) -> bool:
        """Indica se há uma chave de API do Freesound disponível."""
        return bool(self.api_key)

    def search(
        self,
        query: str,
        category: str,
        min_duration_sec: float = 0.0,
        max_duration_sec: float = 300.0,
        page_size: int = 10,
    ) -> list[CandidateTrack]:
        """Busca sons CC0/CC-BY no Freesound usando `preview-hq-ogg` sem exigir OAuth2."""
        if not self.is_configured:
            return []
        filter_expr = (
            f'license:("Creative Commons 0" OR "Attribution") '
            f"duration:[{min_duration_sec} TO {max_duration_sec}]"
        )
        params = urllib.parse.urlencode(
            {
                "query": query,
                "filter": filter_expr,
                "fields": "id,name,username,license,url,previews,duration",
                "page_size": str(page_size),
                "token": self.api_key,
            }
        )
        data = http_get_json(f"{self.SEARCH_URL}?{params}")
        candidates: list[CandidateTrack] = []
        for item in data.get("results", []):
            previews = item.get("previews") or {}
            ogg_url = previews.get("preview-hq-ogg") or previews.get("preview-hq-mp3")
            if not ogg_url:
                continue
            ext = ".ogg" if "ogg" in ogg_url else ".mp3"
            lic = str(item.get("license") or "")
            is_cc0 = "zero" in lic.lower()
            candidates.append(
                CandidateTrack(
                    provider="Freesound API v2",
                    category=category,
                    title=str(item.get("name") or f"freesound_{item.get('id')}").strip(),
                    author=str(item.get("username") or "Freesound User").strip(),
                    source_url=str(item.get("url") or "https://freesound.org"),
                    download_url=ogg_url,
                    license_name="CC0 1.0" if is_cc0 else "CC-BY",
                    license_url=lic,
                    duration_hint_sec=round(float(item.get("duration") or 0.0), 2),
                    extension_hint=ext,
                )
            )
        return candidates


class SampleKitFetcher:
    """Orquestra coleta, download, validação com ffprobe e registro de proveniência."""

    def __init__(self, output_dir: Path) -> None:
        """Configura o diretório de destino e os clientes das fontes suportadas."""
        self.output_dir = output_dir
        self.openverse = OpenverseAudioClient()
        self.ia = InternetArchiveAudioClient()
        self.freesound = FreesoundAudioClient()

    def fetch_first_valid(
        self,
        candidates: list[CandidateTrack],
        dest_prefix: str,
        seen_urls: set[str],
        min_dur: float = 0.2,
        max_dur: float = 420.0,
    ) -> DownloadedAssetMeta | None:
        """Tenta baixar candidatos em ordem até obter um arquivo validado pelo ffprobe."""
        for cand in candidates:
            if cand.download_url in seen_urls or cand.source_url in seen_urls:
                continue
            slug = slugify_filename(cand.title)
            filename = f"{dest_prefix}_{slug}{cand.extension_hint}"
            target_path = self.output_dir / cand.category / filename
            try:
                download_binary(cand.download_url, target_path)
                info = probe_audio(target_path)
                if not (min_dur <= info["duration_sec"] <= max_dur):
                    target_path.unlink(missing_ok=True)
                    continue
                seen_urls.add(cand.download_url)
                seen_urls.add(cand.source_url)
                return DownloadedAssetMeta(
                    category=cand.category,
                    local_file=target_path.relative_to(self.output_dir).as_posix(),
                    provider=cand.provider,
                    title=cand.title,
                    author=cand.author,
                    source_url=cand.source_url,
                    download_url=cand.download_url,
                    license=cand.license_name,
                    license_url=cand.license_url,
                    codec=info["codec"],
                    sample_rate=info["sample_rate"],
                    channels=info["channels"],
                    duration_sec=info["duration_sec"],
                    size_bytes=info["size_bytes"],
                )
            except (urllib.error.URLError, TimeoutError, RuntimeError, OSError) as exc:
                target_path.unlink(missing_ok=True)
                print(f"  [ignorado] {cand.title}: {exc}")
        return None

    def collect_poc_minikit(self) -> list[DownloadedAssetMeta]:
        """Coleta o mini-kit real (7 áudios) para a POC 3 fora do repositório Git."""
        seen_urls: set[str] = set()
        collected: list[DownloadedAssetMeta] = []

        if self.freesound.is_configured:
            print("[info] FREESOUND_API_KEY detectada: Freesound API v2 habilitada como apoio.")
        else:
            print("[info] FREESOUND_API_KEY ausente: usando Openverse + Internet Archive (sem login).")

        # Plano do mini-kit: 2 músicas, 1 ambiente, 1 camada (NASA), 1 elemento, 2 SFX
        specs: list[tuple[str, str, float, float, list[CandidateTrack]]] = []

        # 1. Música A (Dark Ambient / Space)
        m1_cands = self.freesound.search("dark ambient drone space", "music", 30, 300) + self.openverse.search(
            "dark ambient space drone", "music", min_duration_sec=30.0, max_duration_sec=300.0
        )
        specs.append(("music", "01", 25.0, 320.0, m1_cands))

        # 2. Música B (Sci-fi Tension / Industrial)
        m2_cands = self.freesound.search("scifi industrial tension", "music", 30, 300) + self.openverse.search(
            "sci-fi thriller ambient synth", "music", min_duration_sec=30.0, max_duration_sec=300.0
        )
        specs.append(("music", "02", 25.0, 320.0, m2_cands))

        # 3. Ambiente (Spaceship / Machine Hum / Engine Room)
        amb_cands = self.freesound.search("spaceship engine hum loop", "ambience", 10, 120) + self.openverse.search(
            "machine hum", "ambience", min_duration_sec=10.0, max_duration_sec=120.0
        ) + self.openverse.search(
            "industrial drone", "ambience", min_duration_sec=10.0, max_duration_sec=120.0
        )
        specs.append(("ambience", "01", 8.0, 150.0, amb_cands))

        # 4. Camada livre (NASA Audio Collection — comunicação espacial real)
        nasa_cands = self.ia.search_nasa("Apollo*", "layers", rows=20)
        if not nasa_cands:
            nasa_cands = self.ia.search_nasa("", "layers", rows=35)
        specs.append(("layers", "01", 5.0, 180.0, nasa_cands))

        # 5. Elemento contextual (Faíscas / Estática / Vapor)
        elem_cands = self.freesound.search("radio static sparks", "elements", 3, 45) + self.openverse.search(
            "radio static noise", "elements", min_duration_sec=3.0, max_duration_sec=60.0
        )
        specs.append(("elements", "01", 3.0, 60.0, elem_cands))

        # 6. SFX 1 (Alarme sci-fi)
        sfx1_cands = self.freesound.search("sci-fi alarm beep", "sfx", 0.5, 10) + self.openverse.search(
            "alarm sci-fi beep", "sfx", min_duration_sec=0.4, max_duration_sec=12.0
        )
        specs.append(("sfx", "01", 0.3, 15.0, sfx1_cands))

        # 7. SFX 2 (Porta / Impacto mecânico)
        sfx2_cands = self.freesound.search("hydraulic door metal clank", "sfx", 0.5, 10) + self.openverse.search(
            "door slam", "sfx", min_duration_sec=0.4, max_duration_sec=10.0
        ) + self.openverse.search(
            "metal door", "sfx", min_duration_sec=0.4, max_duration_sec=10.0
        )
        specs.append(("sfx", "02", 0.3, 15.0, sfx2_cands))

        for category, prefix, min_d, max_d, cands in specs:
            print(f"[busca] Categoria '{category}' ({len(cands)} candidatos encontrados)...")
            item = self.fetch_first_valid(cands, prefix, seen_urls, min_dur=min_d, max_dur=max_d)
            if item:
                print(
                    f"  [OK] {item.local_file} | {item.duration_sec}s | {item.license} | {item.author}"
                )
                collected.append(item)
            else:
                print(f"  [FALHA] Nenhum candidato válido baixado para '{category}' ({prefix}).")
            time.sleep(0.35)

        meta_path = self.output_dir / "sources_metadata.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(
            json.dumps([asdict(item) for item in collected], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\nMetadados salvos em: {meta_path}")
        return collected


def parse_args() -> argparse.Namespace:
    """Interpreta os argumentos CLI do coletor de amostras reais."""
    parser = argparse.ArgumentParser(
        description="Coleta um mini-kit de áudio real (CC0/CC-BY/NASA) fora do repositório."
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help="Diretório de saída dos áudios brutos (padrão: C:\\Audio\\warden-poc-kit\\raw).",
    )
    return parser.parse_args()


def main() -> None:
    """Executa a coleta do mini-kit real para a POC 3."""
    args = parse_args()
    fetcher = SampleKitFetcher(output_dir=args.output)
    collected = fetcher.collect_poc_minikit()
    print(f"Total coletado com sucesso: {len(collected)} arquivos.")


if __name__ == "__main__":
    main()
