"""Testes da Milestone 3 Backend: Campanhas, Tripulação DP9, Bestiário e Notas."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_campaigns_and_crew_dp9_validation(tmp_path: Path) -> None:
    """Valida CRUD de campanhas, tripulação e regra DP9 `stress >= 2` (HTTP 422)."""
    app = create_app(Settings(audio_dir=tmp_path / "audio", db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)

        camps = client.get("/api/campaigns")
        assert camps.status_code == 200
        assert len(camps.json()) == 1

        new_camp = client.post(
            "/api/campaigns",
            json={"name": "Another Bug Hunt", "description": "Campanha piloto"},
        )
        assert new_camp.status_code == 201
        camp_id = new_camp.json()["id"]

        renamed = client.patch(f"/api/campaigns/{camp_id}", json={"name": "Bug Hunt II"})
        assert renamed.status_code == 200
        assert renamed.json()["name"] == "Bug Hunt II"

        # Stress < 2 deve falhar no POST
        bad_crew = client.post(
            "/api/crew",
            json={"campaign_id": camp_id, "name": "Vance", "stress": 1},
        )
        assert bad_crew.status_code == 422

        crew = client.post(
            "/api/crew",
            json={
                "campaign_id": camp_id,
                "name": "Vance",
                "role_class": "Marine",
                "health": 18,
                "health_max": 18,
                "wounds": 0,
                "wounds_max": 2,
                "stress": 3,
                "conditions": ["Frightened"],
                "last_panic_result": "Adrenalina",
            },
        )
        assert crew.status_code == 201
        crew_id = crew.json()["id"]

        # Stress < 2 deve falhar no PATCH
        bad_patch = client.patch(f"/api/crew/{crew_id}", json={"stress": 1})
        assert bad_patch.status_code == 422

        ok_patch = client.patch(
            f"/api/crew/{crew_id}",
            json={"health": 12, "stress": 5, "conditions": ["Frightened", "Bleeding"]},
        )
        assert ok_patch.status_code == 200
        assert ok_patch.json()["health"] == 12
        assert ok_patch.json()["stress"] == 5
        assert ok_patch.json()["conditions"] == ["Frightened", "Bleeding"]

        assert client.delete(f"/api/crew/{crew_id}").status_code == 204
        assert client.delete(f"/api/crew/{crew_id}").status_code == 404
    finally:
        app.state.engine.dispose()


def test_crew_patch_clamps_health_and_wounds_when_max_reduced(tmp_path: Path) -> None:
    """Garante clamp automático de health e wounds ao reduzir health_max/wounds_max (BUG-04)."""
    app = create_app(Settings(audio_dir=tmp_path / "audio", db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)
        created = client.post(
            "/api/crew",
            json={
                "name": "Ripley",
                "role_class": "Teamster",
                "health": 10,
                "health_max": 10,
                "wounds": 2,
                "wounds_max": 2,
                "stress": 2,
            },
        )
        assert created.status_code == 201
        crew_id = created.json()["id"]

        res_hp = client.patch(f"/api/crew/{crew_id}", json={"health_max": 5})
        assert res_hp.status_code == 200
        assert res_hp.json()["health_max"] == 5
        assert res_hp.json()["health"] == 5

        res_wounds = client.patch(f"/api/crew/{crew_id}", json={"wounds_max": 1})
        assert res_wounds.status_code == 200
        assert res_wounds.json()["wounds_max"] == 1
        assert res_wounds.json()["wounds"] == 1
    finally:
        app.state.engine.dispose()


def test_bestiary_starts_empty_crud_and_search(tmp_path: Path) -> None:
    """Garante que o Bestiário nasce vazio (F3) e suporta CRUD + busca `?q=`."""
    app = create_app(Settings(audio_dir=tmp_path / "audio", db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)

        initial = client.get("/api/bestiary")
        assert initial.status_code == 200
        assert initial.json() == []

        c1 = client.post(
            "/api/bestiary",
            json={
                "name": "Rastejante de Antepara",
                "creature_type": "Horror Biomecânico",
                "combat": 55,
                "instinct": 65,
                "health_max": 45,
                "wounds_max": 2,
                "damage": "2d10",
                "tactical_behavior": "Caça por vibração.",
            },
        )
        assert c1.status_code == 201
        cid = c1.json()["id"]

        search_hit = client.get("/api/bestiary?q=antepara")
        assert search_hit.status_code == 200
        assert len(search_hit.json()) == 1

        search_miss = client.get("/api/bestiary?q=inexistente")
        assert search_miss.status_code == 200
        assert search_miss.json() == []

        upd = client.put(f"/api/bestiary/{cid}", json={"combat": 60})
        assert upd.status_code == 200
        assert upd.json()["combat"] == 60

        assert client.delete(f"/api/bestiary/{cid}").status_code == 204
        assert client.put(f"/api/bestiary/{cid}", json={"combat": 70}).status_code == 404
    finally:
        app.state.engine.dispose()


def test_session_notes_crud_and_autosave(tmp_path: Path) -> None:
    """Valida criação, autosave PUT e remoção de notas de sessão."""
    app = create_app(Settings(audio_dir=tmp_path / "audio", db_path=tmp_path / "warden.db"))
    try:
        client = TestClient(app)

        created = client.post(
            "/api/notes",
            json={"title": "Sessão 01", "content": "Anotação inicial"},
        )
        assert created.status_code == 201
        note_id = created.json()["id"]
        assert created.json()["category"] == "session"
        assert created.json()["preset_id"] is None

        saved = client.put(
            f"/api/notes/{note_id}",
            json={"content": "Antepara B aberta — teste de Sanity."},
        )
        assert saved.status_code == 200
        assert saved.json()["content"] == "Antepara B aberta — teste de Sanity."

        notes = client.get("/api/notes")
        assert notes.status_code == 200
        assert len(notes.json()) == 1

        assert client.delete(f"/api/notes/{note_id}").status_code == 204
        assert client.put(f"/api/notes/{note_id}", json={"content": "X"}).status_code == 404
    finally:
        app.state.engine.dispose()


def test_session_notes_filters_categories_preset_link_and_current_switch(tmp_path: Path) -> None:
    """Valida múltiplas notas, filtros `?category=&q=`, `preset_id` e exclusividade `is_current`."""
    app = create_app(Settings(audio_dir=tmp_path / "audio", db_path=tmp_path / "notes_multi.db"))
    try:
        client = TestClient(app)
        preset_res = client.post("/api/presets", json={"name": "01. HANGAR"})
        assert preset_res.status_code == 201
        preset_id = preset_res.json()["id"]

        n1 = client.post(
            "/api/notes",
            json={
                "title": "Enfermaria B",
                "content": "Cápsula criogênica aberta",
                "category": "location",
                "preset_id": preset_id,
                "is_current": True,
            },
        )
        n2 = client.post(
            "/api/notes",
            json={
                "title": "Dra. Vance",
                "content": "Esconde o cartão vermelho",
                "category": "npc",
                "is_current": True,
            },
        )
        n3 = client.post(
            "/api/notes",
            json={
                "title": "Diário Rasgado",
                "content": "Código 4419 encontrado na Enfermaria",
                "category": "clue",
                "is_current": False,
            },
        )
        assert n1.status_code == 201 and n2.status_code == 201 and n3.status_code == 201
        id1, id2, id3 = n1.json()["id"], n2.json()["id"], n3.json()["id"]

        # Apenas n2 deve estar como is_current após sua criação
        all_notes = client.get("/api/notes").json()
        assert [n["id"] for n in all_notes if n["is_current"]] == [id2]
        assert all_notes[0]["id"] == id2

        # Filtros por categoria e busca case-insensitive em title/content
        npc_notes = client.get("/api/notes?category=npc").json()
        assert [n["id"] for n in npc_notes] == [id2]

        search_enfermaria = client.get("/api/notes?q=enfermaria").json()
        assert {n["id"] for n in search_enfermaria} == {id1, id3}

        search_combo = client.get("/api/notes?category=clue&q=4419").json()
        assert [n["id"] for n in search_combo] == [id3]

        # Desvincular preset_id com None e trocar nota ativa
        unlinked = client.put(
            f"/api/notes/{id1}",
            json={"preset_id": None, "is_current": True},
        )
        assert unlinked.status_code == 200
        assert unlinked.json()["preset_id"] is None
        assert unlinked.json()["is_current"] is True

        refreshed = client.get("/api/notes").json()
        assert [n["id"] for n in refreshed if n["is_current"]] == [id1]

        # Excluir a nota ativa promove a próxima mais recente para is_current
        assert client.delete(f"/api/notes/{id1}").status_code == 204
        after_delete = client.get("/api/notes").json()
        assert len(after_delete) == 2
        assert sum(1 for n in after_delete if n["is_current"]) == 1
    finally:
        app.state.engine.dispose()


def test_session_notes_legacy_db_migration_preserves_existing_rows(tmp_path: Path) -> None:
    """Garante que `init_db()` migra bancos legados preservando notas já salvas."""
    import sqlite3

    db_path = tmp_path / "legacy_warden.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE campaigns (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                is_active BOOLEAN NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            INSERT INTO campaigns (id, name, description, is_active, created_at, updated_at)
            VALUES (
                'camp-leg', 'Campanha Antiga', '', 1,
                '2026-01-01T00:00:00', '2026-01-01T00:00:00'
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE session_notes (
                id VARCHAR(36) PRIMARY KEY,
                campaign_id VARCHAR(36) NOT NULL,
                title VARCHAR(120) NOT NULL,
                content TEXT NOT NULL DEFAULT '',
                is_current BOOLEAN NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            INSERT INTO session_notes (
                id, campaign_id, title, content, is_current, created_at, updated_at
            ) VALUES (
                'note-leg', 'camp-leg', 'Nota Legada', 'Texto preservado!', 1,
                '2026-01-01T00:00:00', '2026-01-01T00:00:00'
            );
            """
        )
        conn.commit()
    finally:
        conn.close()

    app = create_app(Settings(audio_dir=tmp_path / "audio", db_path=db_path))
    try:
        client = TestClient(app)
        res = client.get("/api/notes?campaign_id=camp-leg")
        assert res.status_code == 200
        rows = res.json()
        assert len(rows) == 1
        assert rows[0]["id"] == "note-leg"
        assert rows[0]["title"] == "Nota Legada"
        assert rows[0]["content"] == "Texto preservado!"
        assert rows[0]["category"] == "session"
        assert rows[0]["preset_id"] is None
    finally:
        app.state.engine.dispose()
