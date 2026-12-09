"""Curadoria automatizada do Kit Mínimo M0 (PRD §6 — ~55 áudios reais) fora do Git.

Este script busca e baixa áudios CC0, CC-BY e Domínio Público (Openverse API v1 e
Internet Archive / NASA Audio Collection — com suporte opcional a FREESOUND_API_KEY),
organiza em subpastas compatíveis com `scripts/prepare_audio.py`, executa a normalização
para OGG Opus 48 kHz e enriquece o `library.yaml` com ambientes, variantes, elementos,
categorias de SFX e créditos TASL CC-BY 4.0.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

USER_AGENT = "WardenDeskKitBuilder/1.0 (+local-ttrpg)"
DEFAULT_BASE_DIR = Path(r"C:\Audio\warden-kit-m0")
AUDIO_EXTENSIONS = {".wav", ".flac", ".ogg", ".opus", ".mp3", ".m4a", ".aac"}


@dataclass(frozen=True)
class SlotSpec:
    """Especificação de um ativo do Kit Mínimo M0 a ser coletado."""

    slot_key: str
    rel_dir: str
    filename_stem: str
    display_title: str
    queries: tuple[str, ...]
    min_dur: float
    max_dur: float
    sfx_category: str | None = None
    provider_hint: str = "openverse"
    tags: tuple[str, ...] = ()


@dataclass
class CandidateTrack:
    """Candidato de áudio retornado por uma API de curadoria livre."""

    provider: str
    title: str
    author: str
    source_url: str
    download_url: str
    license_name: str
    license_url: str
    duration_sec: float | None
    extension_hint: str


def build_kit_specs() -> list[SlotSpec]:
    """Retorna a lista declarativa dos 56 ativos do Kit Mínimo M0 (PRD §6)."""
    specs: list[SlotSpec] = [
        # --- MÚSICAS (20 faixas: 9 zonas x 2 + 2 combate) ---
        SlotSpec(
            "mus_routine_1",
            "music/routine",
            "01_rotina_orbital",
            "Rotina Orbital",
            ("space ambient calm", "ambient synth pad calm", "soft drone ambient"),
            25,
            360,
        ),
        SlotSpec(
            "mus_routine_2",
            "music/routine",
            "02_turno_calmo",
            "Turno de Operação",
            ("sci fi ambient calm", "minimal ambient synth", "peaceful space drone"),
            25,
            360,
        ),
        SlotSpec(
            "mus_mystery_1",
            "music/mystery",
            "01_anomalia_sensor",
            "Anomalia nos Sensores",
            ("mysterious space ambient", "mystery dark synth", "sci fi mystery drone"),
            25,
            360,
        ),
        SlotSpec(
            "mus_mystery_2",
            "music/mystery",
            "02_sinal_desconhecido",
            "Sinal Desconhecido",
            ("alien mystery ambient", "eerie synth pad", "enigmatic ambient"),
            25,
            360,
        ),
        SlotSpec(
            "mus_hunt_1",
            "music/hunt",
            "01_cacada_corredor",
            "Caçada no Corredor",
            ("tense dark synth", "suspense pulse dark", "sci fi tension loop"),
            20,
            360,
        ),
        SlotSpec(
            "mus_hunt_2",
            "music/hunt",
            "02_rastreamento_hostil",
            "Rastreamento Hostil",
            ("industrial tension dark", "thriller pulse synth", "dark chase ambient"),
            20,
            360,
        ),
        SlotSpec(
            "mus_panic_1",
            "music/panic",
            "01_falha_contencao",
            "Falha de Contenção",
            ("panic horror intense", "chaotic dark industrial", "alarm tension synth"),
            18,
            360,
        ),
        SlotSpec(
            "mus_panic_2",
            "music/panic",
            "02_colapso_sistema",
            "Colapso de Sistema",
            ("intense horror drone", "distorted industrial dark", "crisis synth dark"),
            18,
            360,
        ),
        SlotSpec(
            "mus_horror_1",
            "music/horror",
            "01_vazio_abissal",
            "Vazio Abissal",
            ("horror dark ambient", "creepy sci fi drone", "scary atmosphere drone"),
            25,
            360,
        ),
        SlotSpec(
            "mus_horror_2",
            "music/horror",
            "02_presenca_estranha",
            "Presença nas Anteparas",
            ("nightmare drone dark", "terrifying ambient", "eerie horror soundscape"),
            25,
            360,
        ),
        SlotSpec(
            "mus_tragedy_1",
            "music/tragedy",
            "01_perda_tripulacao",
            "Perda na Tripulação",
            ("sad ambient piano dark", "melancholic drone pad", "tragic ambient synth"),
            25,
            360,
        ),
        SlotSpec(
            "mus_tragedy_2",
            "music/tragedy",
            "02_memorial_estelar",
            "Memorial Estelar",
            ("somber ambient strings", "lonely melancholic pad", "sad space ambient"),
            25,
            360,
        ),
        SlotSpec(
            "mus_isolation_1",
            "music/isolation",
            "01_deriva_espacial",
            "À Deriva no Vácuo",
            ("deep space drone", "lonely space wind", "void ambient drone"),
            25,
            360,
        ),
        SlotSpec(
            "mus_isolation_2",
            "music/isolation",
            "02_orbita_morta",
            "Órbita Morta",
            ("cold space atmosphere", "empty space drone", "cosmic isolation ambient"),
            25,
            360,
        ),
        SlotSpec(
            "mus_paranoia_1",
            "music/paranoia",
            "01_desconfianca_fria",
            "Desconfiança Fria",
            ("unsettling dark drone", "paranoia ambient", "creepy subtle drone"),
            25,
            360,
        ),
        SlotSpec(
            "mus_paranoia_2",
            "music/paranoia",
            "02_vigilancia_constante",
            "Vigilância Constante",
            ("suspense dark ambient", "tense minimalist drone", "eerie pulse ambient"),
            25,
            360,
        ),
        SlotSpec(
            "mus_silence_1",
            "music/silence",
            "01_silencio_subgrave",
            "Silêncio Subgrave",
            ("low sub drone quiet", "minimal room tone dark", "soft low rumble"),
            20,
            360,
        ),
        SlotSpec(
            "mus_silence_2",
            "music/silence",
            "02_vacuo_neutro",
            "Vácuo Neutro",
            ("quiet space tone", "subtle low hum", "minimal dark drone"),
            20,
            360,
        ),
        SlotSpec(
            "mus_combat_1",
            "music/combat",
            "01_combate_industrial",
            "Combate Industrial",
            ("industrial action loop", "dark cyber combat", "aggressive electronic beat"),
            20,
            360,
        ),
        SlotSpec(
            "mus_combat_2",
            "music/combat",
            "02_fogo_cruzado",
            "Fogo Cruzado no Convés",
            ("dark techno battle", "heavy synth action", "intense percussion loop"),
            20,
            360,
        ),
        # --- AMBIENTES (3 base) + VARIANTES (4 extras) ---
        SlotSpec(
            "amb_cargo_normal",
            "ambience",
            "01_cargueiro_normal",
            "Cargueiro Industrial (Normal)",
            ("spaceship engine hum", "industrial machine hum", "ship engine room drone"),
            18,
            240,
        ),
        SlotSpec(
            "var_cargo_emerg",
            "variants",
            "01_cargueiro_emergencia",
            "Cargueiro (Emergência)",
            ("industrial alarm hum", "engine rumble alarm", "factory machinery loud"),
            15,
            240,
        ),
        SlotSpec(
            "var_cargo_nopow",
            "variants",
            "02_cargueiro_sem_energia",
            "Cargueiro (Sem Energia)",
            ("dark empty room tone", "metal ship creak dark", "cold hollow wind interior"),
            15,
            240,
        ),
        SlotSpec(
            "amb_station_normal",
            "ambience",
            "02_estacao_normal",
            "Estação Orbital (Normal)",
            ("server room hum", "air conditioning hum", "sci fi laboratory hum"),
            18,
            240,
        ),
        SlotSpec(
            "var_station_emerg",
            "variants",
            "03_estacao_emergencia",
            "Estação Orbital (Emergência)",
            ("electric buzz hum", "generator noise loop", "alarm siren distant"),
            15,
            240,
        ),
        SlotSpec(
            "amb_surface_normal",
            "ambience",
            "03_superficie_normal",
            "Superfície Hostil (Normal)",
            ("desolate wind howling", "alien planet wind", "cold desert wind loop"),
            18,
            240,
        ),
        SlotSpec(
            "var_surface_emerg",
            "variants",
            "04_superficie_tempestade",
            "Superfície Hostil (Tempestade)",
            ("heavy wind storm howling", "blizzard wind strong", "sandstorm wind roar"),
            15,
            240,
        ),
        # --- ELEMENTOS CONTEXTUAIS (9 = 3 por ambiente) ---
        SlotSpec(
            "elem_vent",
            "elements",
            "01_ventilacao_casco",
            "Ventilação do Casco",
            ("air vent fan loop", "ventilation duct noise", "fan hum steady"),
            10,
            120,
        ),
        SlotSpec(
            "elem_steam",
            "elements",
            "02_vazamento_vapor",
            "Vazamento de Vapor",
            ("steam hiss pipe", "gas leak hiss", "pressure steam release"),
            8,
            120,
        ),
        SlotSpec(
            "elem_creak",
            "elements",
            "03_rangido_metalico",
            "Rangido de Casco",
            ("metal creak groan", "ship hull creaking", "heavy iron creak"),
            6,
            120,
        ),
        SlotSpec(
            "elem_beeps",
            "elements",
            "04_bipes_terminal",
            "Telemetria de Terminal",
            ("computer telemetry beep", "sci fi computer loop", "data processing beeps"),
            8,
            120,
        ),
        SlotSpec(
            "elem_elec",
            "elements",
            "05_zumbido_eletrico",
            "Zumbido Elétrico",
            ("fluorescent light buzz", "high voltage hum", "electric transformer buzz"),
            10,
            120,
        ),
        SlotSpec(
            "elem_intercom",
            "elements",
            "06_ruido_interfone",
            "Ruído de Interfone",
            ("radio static noise", "white noise radio loop", "analog static hum"),
            10,
            120,
        ),
        SlotSpec(
            "elem_gust",
            "elements",
            "07_rajada_vento",
            "Rajadas Cortantes",
            ("wind whistling eerie", "strong wind gust", "arctic wind loop"),
            10,
            120,
        ),
        SlotSpec(
            "elem_dust",
            "elements",
            "08_poeira_casco",
            "Poeira no Capacete",
            ("gravel sand wind", "rain on metal roof", "debris wind noise"),
            10,
            120,
        ),
        SlotSpec(
            "elem_quake",
            "elements",
            "09_tremor_sismico",
            "Tremor Sísmico",
            ("deep rumble earthquake", "subterranean rumble", "low thunder rumble"),
            10,
            120,
        ),
        # --- CAMADAS LIVRES (3) ---
        SlotSpec(
            "layer_nasa",
            "layers",
            "01_comunicacao_nasa",
            "Comunicações NASA (Rádio)",
            ("Apollo 16", "Apollo 11", "NASA radio"),
            20,
            300,
            provider_hint="nasa",
        ),
        SlotSpec(
            "layer_radio",
            "layers",
            "02_estatica_radio",
            "Estática de Rádio",
            ("shortwave radio static", "radio interference tuning", "walkie talkie static"),
            12,
            180,
        ),
        SlotSpec(
            "layer_sonar",
            "layers",
            "03_ping_radar",
            "Ping de Radar / Sonar",
            ("submarine sonar ping", "radar beep loop", "sonar pulse"),
            8,
            180,
        ),
        # --- SFX (15 distribuídos nas 5 categorias) ---
        SlotSpec(
            "sfx_airlock",
            "sfx",
            "01_selagem_airlock",
            "Selagem de Airlock",
            ("airlock door sci fi", "pneumatic door hiss", "hydraulic door"),
            0.4,
            12,
            sfx_category="ship_mech",
            tags=("nave", "porta"),
        ),
        SlotSpec(
            "sfx_door",
            "sfx",
            "02_porta_metalica",
            "Porta Metálica Pesada",
            ("heavy metal door slam", "metal door close", "vault door clank"),
            0.3,
            10,
            sfx_category="ship_mech",
            tags=("nave", "porta"),
        ),
        SlotSpec(
            "sfx_spark",
            "sfx",
            "03_curto_circuito",
            "Curto-Circuito / Faísca",
            ("electric spark zap", "short circuit spark", "electrical arc"),
            0.2,
            8,
            sfx_category="ship_mech",
            tags=("eletrico", "falha"),
        ),
        SlotSpec(
            "sfx_hull",
            "sfx",
            "04_impacto_casco",
            "Impacto no Casco",
            ("heavy metal impact bang", "metal clang hit", "deep metallic thud"),
            0.3,
            10,
            sfx_category="ship_mech",
            tags=("casco", "impacto"),
        ),
        SlotSpec(
            "sfx_alarm",
            "sfx",
            "05_alarme_proximidade",
            "Alarme de Proximidade",
            ("sci fi alarm warning", "spaceship alarm beep", "emergency warning siren"),
            0.5,
            12,
            sfx_category="alert_combat",
            tags=("alerta", "sirene"),
        ),
        SlotSpec(
            "sfx_gunshot",
            "sfx",
            "06_disparo_arma",
            "Disparo / Impacto Balístico",
            ("sci fi gunshot laser", "shotgun blast", "heavy rifle shot"),
            0.2,
            8,
            sfx_category="alert_combat",
            tags=("combate", "arma"),
        ),
        SlotSpec(
            "sfx_breach",
            "sfx",
            "07_alerta_despressurizacao",
            "Alerta de Despressurização",
            ("klaxon alarm warning", "red alert siren", "alarm buzzer loud"),
            0.5,
            12,
            sfx_category="alert_combat",
            tags=("alerta", "emergencia"),
        ),
        SlotSpec(
            "sfx_roar",
            "sfx",
            "08_rugido_criatura",
            "Rugido Alienígena",
            ("monster growl roar", "alien creature screech", "creature snarl horror"),
            0.4,
            12,
            sfx_category="creature_horror",
            tags=("criatura", "terror"),
        ),
        SlotSpec(
            "sfx_whisper",
            "sfx",
            "09_sussurro_duto",
            "Sussurro no Duto",
            ("creepy whisper horror", "ghostly whisper", "eerie voice whisper"),
            0.5,
            12,
            sfx_category="creature_horror",
            tags=("terror", "voz"),
        ),
        SlotSpec(
            "sfx_screech",
            "sfx",
            "10_estalo_organico",
            "Estalo Metálico / Garra",
            ("metal scrape horror", "creature hiss screech", "claw scratch metal"),
            0.3,
            10,
            sfx_category="creature_horror",
            tags=("criatura", "metal"),
        ),
        SlotSpec(
            "sfx_heartbeat",
            "sfx",
            "11_batimento_cardiaco",
            "Batimento Cardíaco",
            ("heartbeat fast thump", "heart beat pulse", "pounding heartbeat"),
            1.0,
            15,
            sfx_category="human",
            tags=("panico", "humano"),
        ),
        SlotSpec(
            "sfx_breath",
            "sfx",
            "12_respiracao_ofegante",
            "Respiração Ofegante (EVA)",
            ("heavy breathing panic", "gas mask breathing", "scared gasp breath"),
            0.5,
            12,
            sfx_category="human",
            tags=("eva", "humano"),
        ),
        SlotSpec(
            "sfx_steps",
            "sfx",
            "13_passos_metalicos",
            "Passos no Convés Metálico",
            ("footsteps on metal", "heavy boots metal", "running metal stairs"),
            0.5,
            12,
            sfx_category="human",
            tags=("passos", "humano"),
        ),
        SlotSpec(
            "sfx_thunder",
            "sfx",
            "14_estrondo_distante",
            "Estrondo Distante",
            ("distant explosion rumble", "deep boom impact", "thunder crack distant"),
            0.5,
            12,
            sfx_category="ambience",
            tags=("explosao", "ambiente"),
        ),
        SlotSpec(
            "sfx_debris",
            "sfx",
            "15_queda_destrocos",
            "Queda de Destroços",
            ("metal debris crash", "falling rocks rubble", "glass metal shatter"),
            0.4,
            12,
            sfx_category="ambience",
            tags=("destrocos", "ambiente"),
        ),
        # --- STINGERS (2) ---
        SlotSpec(
            "stinger_terror",
            "stingers",
            "01_stinger_terror",
            "Stinger de Terror Industrial",
            ("horror stinger hit", "scary cinematic hit", "dark suspense boom"),
            0.8,
            12,
            sfx_category="creature_horror",
            tags=("stinger", "terror"),
        ),
        SlotSpec(
            "stinger_alert",
            "stingers",
            "02_stinger_impacto",
            "Stinger de Impacto Crítico",
            ("cinematic dramatic hit", "braam sci fi impact", "metal horror slam"),
            0.8,
            12,
            sfx_category="alert_combat",
            tags=("stinger", "alerta"),
        ),
    ]
    return specs


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 25) -> Any:
    """Executa HTTP GET retornando JSON decodificado com retries leves em 429/5xx."""
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    for attempt in range(3):
        req = urllib.request.Request(url, headers=req_headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 500, 502, 503, 504} and attempt < 2:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise
        except urllib.error.URLError:
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    return {}


def download_binary(url: str, dest_path: Path, timeout: int = 45) -> int:
    """Baixa arquivo binário para `dest_path` e retorna o tamanho em bytes."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, dest_path.open("wb") as fp:
        shutil.copyfileobj(resp, fp)
    return dest_path.stat().st_size


def probe_audio(file_path: Path) -> dict[str, Any]:
    """Valida stream de áudio com `ffprobe` e retorna codec, sample_rate e duração."""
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
        raise RuntimeError(res.stderr.strip() or "ffprobe error")
    payload = json.loads(res.stdout or "{}")
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    if not streams:
        raise RuntimeError("sem stream de áudio")
    duration = float(fmt.get("duration") or 0.0)
    if duration <= 0.05:
        raise RuntimeError(f"duração inválida: {duration}")
    return {
        "codec": str(streams[0].get("codec_name") or "unknown"),
        "sample_rate": int(streams[0].get("sample_rate") or 0),
        "channels": int(streams[0].get("channels") or 0),
        "duration_sec": round(duration, 2),
        "size_bytes": int(fmt.get("size") or file_path.stat().st_size),
    }


class OpenverseClient:
    """Cliente Openverse API v1 para busca de áudios CC0 e CC-BY com cache de queries."""

    BASE_URL = "https://api.openverse.org/v1/audio/"

    def __init__(self) -> None:
        """Inicializa o cache em memória de buscas Openverse."""
        self._cache: dict[str, list[CandidateTrack]] = {}

    def search(self, query: str, min_dur: float, max_dur: float) -> list[CandidateTrack]:
        """Busca candidatos CC0/CC-BY filtrando pela faixa de duração."""
        if query not in self._cache:
            params = urllib.parse.urlencode({"q": query, "license": "cc0,by", "page_size": "20"})
            data = http_get_json(f"{self.BASE_URL}?{params}")
            parsed: list[CandidateTrack] = []
            for item in data.get("results", []):
                dl_url = str(item.get("url") or "").strip()
                if not dl_url:
                    continue
                dur_ms = item.get("duration")
                dur_sec = (float(dur_ms) / 1000.0) if dur_ms else None
                ext = Path(urllib.parse.urlparse(dl_url).path).suffix.lower()
                if ext not in AUDIO_EXTENSIONS:
                    ext = ".mp3"
                lic = str(item.get("license") or "by").upper()
                lic_ver = str(item.get("license_version") or "4.0")
                lic_name = "CC0 1.0" if lic == "CC0" else f"CC-{lic} {lic_ver}"
                parsed.append(
                    CandidateTrack(
                        provider=f"Openverse ({item.get('source', 'freesound')})",
                        title=str(item.get("title") or "Untitled").strip(),
                        author=str(item.get("creator") or "Unknown").strip(),
                        source_url=str(item.get("foreign_landing_url") or dl_url).strip(),
                        download_url=dl_url,
                        license_name=lic_name,
                        license_url=str(item.get("license_url") or "").strip(),
                        duration_sec=dur_sec,
                        extension_hint=ext,
                    )
                )
            self._cache[query] = parsed
            time.sleep(0.35)

        return [
            c
            for c in self._cache[query]
            if c.duration_sec is None or (min_dur <= c.duration_sec <= max_dur)
        ]


class NasaArchiveClient:
    """Cliente leve para Internet Archive (NASA Audio Collection — Domínio Público)."""

    SEARCH_URL = "https://archive.org/advancedsearch.php"

    def search(self, query: str) -> list[CandidateTrack]:
        """Busca faixas OGG/MP3 na coleção pública `nasaaudiocollection`."""
        params = urllib.parse.urlencode(
            {
                "q": f"collection:nasaaudiocollection AND ({query})",
                "fl[]": "identifier,title,creator",
                "rows": "6",
                "output": "json",
            }
        )
        data = http_get_json(f"{self.SEARCH_URL}?{params}")
        candidates: list[CandidateTrack] = []
        for doc in data.get("response", {}).get("docs", []):
            identifier = doc.get("identifier")
            if not identifier:
                continue
            try:
                meta = http_get_json(f"https://archive.org/metadata/{identifier}")
            except Exception:
                continue
            for file_info in meta.get("files", []):
                name = str(file_info.get("name") or "")
                ext = Path(name).suffix.lower()
                if ext not in {".ogg", ".mp3", ".wav"}:
                    continue
                size_val = int(file_info.get("size") or 0)
                if size_val <= 10_000 or size_val > 15_000_000:
                    continue
                dl_url = f"https://archive.org/download/{identifier}/{urllib.parse.quote(name)}"
                candidates.append(
                    CandidateTrack(
                        provider="Internet Archive (NASA)",
                        title=str(doc.get("title") or identifier),
                        author=f"{doc.get('creator') or 'NASA'} / NASA",
                        source_url=f"https://archive.org/details/{identifier}",
                        download_url=dl_url,
                        license_name="Public Domain (NASA)",
                        license_url="https://www.nasa.gov/nasa-brand-center/images-and-media/",
                        duration_sec=None,
                        extension_hint=ext,
                    )
                )
                break
        return candidates


def collect_kit_raw(raw_dir: Path, specs: list[SlotSpec]) -> dict[str, dict[str, Any]]:
    """Baixa todos os slots do Kit M0 em `raw_dir`, evitando duplicatas e pulando já existentes."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = raw_dir / "sources_metadata.json"
    existing_meta: dict[str, dict[str, Any]] = {}
    if metadata_path.exists():
        loaded = json.loads(metadata_path.read_text(encoding="utf-8"))
        for item in loaded.get("assets", []):
            existing_meta[item["local_file"]] = item

    used_urls: set[str] = {item.get("source_url", "") for item in existing_meta.values()}
    openverse = OpenverseClient()
    nasa = NasaArchiveClient()

    slot_to_rel_ogg: dict[str, dict[str, Any]] = {}
    collected_records: list[dict[str, Any]] = []

    for idx, spec in enumerate(specs, start=1):
        target_folder = raw_dir / spec.rel_dir
        target_folder.mkdir(parents=True, exist_ok=True)

        # Reaproveita arquivo já baixado em execução anterior
        existing_files = [
            p
            for p in target_folder.glob(f"{spec.filename_stem}.*")
            if p.suffix.lower() in AUDIO_EXTENSIONS
        ]
        if existing_files:
            rel_path = existing_files[0].relative_to(raw_dir).as_posix()
            rec = existing_meta.get(rel_path)
            if rec:
                collected_records.append(rec)
                slot_to_rel_ogg[spec.slot_key] = {
                    "rel_ogg": Path(rel_path).with_suffix(".ogg").as_posix(),
                    "spec": spec,
                }
                print(f"[{idx:02d}/{len(specs)}] CACHE {rel_path}")
                continue

        downloaded = False
        for query in spec.queries:
            try:
                candidates = (
                    nasa.search(query)
                    if spec.provider_hint == "nasa"
                    else openverse.search(query, spec.min_dur, spec.max_dur)
                )
            except Exception as exc:
                print(f"[{idx:02d}/{len(specs)}] WARN busca '{query}': {exc}")
                continue

            for cand in candidates:
                if cand.source_url in used_urls:
                    continue
                dest = target_folder / f"{spec.filename_stem}{cand.extension_hint}"
                try:
                    download_binary(cand.download_url, dest)
                    info = probe_audio(dest)
                except Exception:
                    if dest.exists():
                        dest.unlink(missing_ok=True)
                    continue

                rel_posix = dest.relative_to(raw_dir).as_posix()
                used_urls.add(cand.source_url)
                rec = {
                    "slot_key": spec.slot_key,
                    "local_file": rel_posix,
                    "title": spec.display_title,
                    "original_title": cand.title,
                    "author": cand.author,
                    "source_url": cand.source_url,
                    "license": cand.license_name,
                    "license_url": cand.license_url,
                    "provider": cand.provider,
                    "duration_sec": info["duration_sec"],
                }
                collected_records.append(rec)
                slot_to_rel_ogg[spec.slot_key] = {
                    "rel_ogg": Path(rel_posix).with_suffix(".ogg").as_posix(),
                    "spec": spec,
                }
                print(
                    f"[{idx:02d}/{len(specs)}] OK {rel_posix} "
                    f"({info['duration_sec']}s | {cand.license_name})"
                )
                downloaded = True
                break

            if downloaded:
                break

        if not downloaded:
            print(f"[{idx:02d}/{len(specs)}] MISS {spec.slot_key} ({spec.display_title})")

    metadata_path.write_text(
        json.dumps({"assets": collected_records}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return slot_to_rel_ogg


def enrich_library_manifest(
    raw_dir: Path,
    processed_dir: Path,
    slot_map: dict[str, dict[str, Any]],
) -> None:
    """Enriquece `library.yaml` com títulos PT-BR, créditos TASL, categorias SFX e ambientes."""
    manifest_path = processed_dir / "library.yaml"
    data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))

    # Carrega metadados reais de proveniência salvos na coleta
    meta_by_ogg: dict[str, dict[str, Any]] = {}
    meta_path = raw_dir / "sources_metadata.json"
    if meta_path.exists():
        raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for item in raw_meta.get("assets", []):
            ogg_rel = Path(str(item.get("local_file", ""))).with_suffix(".ogg").as_posix()
            meta_by_ogg[ogg_rel] = item

    file_to_asset: dict[str, dict[str, Any]] = {
        str(a.get("file")): a for a in data.get("assets", [])
    }

    slot_to_asset_id: dict[str, str] = {}
    for slot_key, entry in slot_map.items():
        rel_ogg = entry["rel_ogg"]
        spec: SlotSpec = entry["spec"]
        asset = file_to_asset.get(rel_ogg)
        if not asset:
            continue
        asset["title"] = spec.display_title
        if spec.sfx_category:
            asset["category"] = spec.sfx_category
        if spec.tags:
            asset["tags"] = list(spec.tags)
        meta = meta_by_ogg.get(rel_ogg)
        if meta:
            asset["credit"] = {
                "author": meta.get("author") or "Unknown",
                "source_url": meta.get("source_url") or "",
                "license": meta.get("license") or "CC-BY 4.0",
                "license_url": meta.get("license_url") or None,
                "modified": True,
                "modification_note": "Normalizado para OGG Opus 48 kHz (Warden Desk).",
            }
        slot_to_asset_id[slot_key] = str(asset["id"])

    def _variants(mapping: dict[str, str]) -> dict[str, str]:
        return {k: slot_to_asset_id[v] for k, v in mapping.items() if v in slot_to_asset_id}

    def _elements(items: list[tuple[str, str, str, str]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for elem_id, name, icon, slot_key in items:
            if slot_key in slot_to_asset_id:
                out.append(
                    {
                        "id": elem_id,
                        "name": name,
                        "icon": icon,
                        "asset_id": slot_to_asset_id[slot_key],
                        "default_gain": 0.65,
                    }
                )
        return out

    environments: list[dict[str, Any]] = []
    cargo_vars = _variants(
        {
            "normal": "amb_cargo_normal",
            "emergency": "var_cargo_emerg",
            "no_power": "var_cargo_nopow",
        }
    )
    if cargo_vars:
        environments.append(
            {
                "id": "cargo_freighter",
                "name": "Cargueiro Industrial",
                "category": "ship",
                "icon": "ship",
                "tags": ["nave", "industrial", "casco"],
                "variants": cargo_vars,
                "elements": _elements(
                    [
                        ("vent", "Ventilação", "wind", "elem_vent"),
                        ("steam", "Vapor", "flame", "elem_steam"),
                        ("creak", "Casco", "wrench", "elem_creak"),
                    ]
                ),
            }
        )

    station_vars = _variants(
        {
            "normal": "amb_station_normal",
            "emergency": "var_station_emerg",
        }
    )
    if station_vars:
        environments.append(
            {
                "id": "orbital_station",
                "name": "Estação Orbital",
                "category": "station",
                "icon": "satellite",
                "tags": ["estacao", "laboratorio", "frio"],
                "variants": station_vars,
                "elements": _elements(
                    [
                        ("beeps", "Terminal", "cpu", "elem_beeps"),
                        ("elec", "Elétrico", "zap", "elem_elec"),
                        ("intercom", "Interfone", "radio", "elem_intercom"),
                    ]
                ),
            }
        )

    surface_vars = _variants(
        {
            "normal": "amb_surface_normal",
            "emergency": "var_surface_emerg",
        }
    )
    if surface_vars:
        environments.append(
            {
                "id": "hostile_surface",
                "name": "Superfície Hostil",
                "category": "surface",
                "icon": "mountain",
                "tags": ["planeta", "vento", "externo"],
                "variants": surface_vars,
                "elements": _elements(
                    [
                        ("gust", "Rajadas", "wind", "elem_gust"),
                        ("dust", "Poeira", "cloud", "elem_dust"),
                        ("quake", "Sísmico", "activity", "elem_quake"),
                    ]
                ),
            }
        )

    data["environments"] = environments
    manifest_path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def main() -> int:
    """Ponto de entrada CLI para montar o Kit Mínimo M0 completo fora do Git."""
    parser = argparse.ArgumentParser(description="Monta o Kit Mínimo M0 (~55 áudios reais).")
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=DEFAULT_BASE_DIR,
        help="Pasta base fora do Git (padrão: C:\\Audio\\warden-kit-m0)",
    )
    parser.add_argument(
        "--skip-prepare",
        action="store_true",
        help="Apenas baixa os arquivos brutos sem rodar prepare_audio.py.",
    )
    args = parser.parse_args()

    raw_dir = args.base_dir / "raw"
    processed_dir = args.base_dir / "processed"
    specs = build_kit_specs()

    print(f"=== Coletando Kit Mínimo M0 ({len(specs)} ativos) em {raw_dir} ===")
    slot_map = collect_kit_raw(raw_dir, specs)
    print(f"=== Coleta concluída: {len(slot_map)}/{len(specs)} ativos ===")

    if args.skip_prepare:
        return 0

    prepare_script = Path(__file__).resolve().parent / "prepare_audio.py"
    cmd = [
        sys.executable,
        str(prepare_script),
        "-i",
        str(raw_dir),
        "-o",
        str(processed_dir),
        "--generate-manifest",
        "--loop-crossfade",
        "2.0",
    ]
    print(f"=== Processando com prepare_audio.py -> {processed_dir} ===")
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        print(f"ERRO no prepare_audio.py (exit {res.returncode})")
        return res.returncode

    enrich_library_manifest(raw_dir, processed_dir, slot_map)
    print(f"=== Kit M0 pronto! Aponte WARDEN_AUDIO_DIR={processed_dir} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
