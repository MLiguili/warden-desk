"""Gerenciamento de engine SQLite em modo WAL e sessões SQLModel (ADR-002)."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import Engine, event, text
from sqlmodel import Session, create_engine, select

from app.config import Settings
from app.models.db_models import (
    AppPreferences,
    Campaign,
    SchemaMeta,
    SessionStateRecord,
)

CURRENT_SCHEMA_VERSION = 1


def _configure_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
    """Ativa WAL, foreign_keys e synchronous=NORMAL a cada conexão SQLite."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.close()


def create_db_engine(db_path: Path) -> Engine:
    """Cria a engine SQLite garantindo a pasta pai e os PRAGMAs recomendados."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _configure_sqlite_pragmas)
    return engine


def _migrate_session_notes_columns(engine: Engine) -> None:
    """Garante colunas `category` e `preset_id` em bancos SQLite legados (Issue #19)."""
    with engine.begin() as conn:
        cols = {
            row[1] for row in conn.execute(text("PRAGMA table_info(session_notes);")).fetchall()
        }
        if not cols:
            return
        if "category" not in cols:
            conn.execute(
                text(
                    "ALTER TABLE session_notes "
                    "ADD COLUMN category VARCHAR(24) NOT NULL DEFAULT 'session';"
                )
            )
        if "preset_id" not in cols:
            conn.execute(text("ALTER TABLE session_notes ADD COLUMN preset_id VARCHAR(64);"))


def init_db(engine: Engine, settings: Settings) -> None:
    """Cria as tabelas, migra colunas legadas e garante registros iniciais."""
    from sqlmodel import SQLModel

    from app.models import db_models as _db_models  # noqa: F401

    SQLModel.metadata.create_all(engine)
    _migrate_session_notes_columns(engine)

    with Session(engine) as session:
        meta = session.get(SchemaMeta, CURRENT_SCHEMA_VERSION)
        if not meta:
            session.add(SchemaMeta(version=CURRENT_SCHEMA_VERSION))

        prefs = session.get(AppPreferences, 1)
        if not prefs:
            session.add(
                AppPreferences(
                    id=1,
                    crossfade_seconds=settings.crossfade_seconds,
                    combat_crossfade_seconds=settings.combat_crossfade_seconds,
                    stinger_duck_enabled=settings.stinger_duck_enabled,
                )
            )

        campaigns = session.exec(select(Campaign)).all()
        if not campaigns:
            default_campaign = Campaign(
                name="Campanha Padrão",
                description="Campanha inicial do Warden Desk.",
                is_active=True,
            )
            session.add(default_campaign)
            session.flush()
            active_campaign_id = default_campaign.id
        else:
            active = next((item for item in campaigns if item.is_active), campaigns[0])
            active_campaign_id = active.id

        state_row = session.get(SessionStateRecord, 1)
        if not state_row:
            session.add(
                SessionStateRecord(
                    id=1,
                    version=1,
                    active_campaign_id=active_campaign_id,
                    mood_zone_id="silence",
                )
            )
        elif not state_row.active_campaign_id:
            state_row.active_campaign_id = active_campaign_id

        session.commit()


def get_session(request: Request) -> Generator[Session, None, None]:
    """Fornece uma sessão SQLModel escopada por requisição HTTP."""
    with Session(request.app.state.engine) as session:
        yield session
