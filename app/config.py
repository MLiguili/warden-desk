"""Configurações de runtime do Warden Desk via pydantic-settings (ADR-008)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parâmetros configuráveis do aplicativo lidos do `.env` ou ambiente."""

    model_config = SettingsConfigDict(
        env_prefix="WARDEN_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Warden Desk"
    app_version: str = "0.1.0"
    host: str = "127.0.0.1"
    port: int = Field(default=8420, ge=1024, le=65535)
    audio_dir: Path = Path("./audio-library")
    db_path: Path = Path("./data/warden_desk.db")
    log_path: Path = Path("./data/warden_desk.log")
    crossfade_seconds: float = Field(default=3.0, ge=2.0, le=4.0)
    combat_crossfade_seconds: float = Field(default=1.2, ge=0.2, le=1.5)
    stinger_duck_enabled: bool = True
    auto_open_browser: bool = True
    reload: bool = False


@lru_cache
def get_settings() -> Settings:
    """Retorna a instância cacheada de Settings para injeção no FastAPI."""
    return Settings()
