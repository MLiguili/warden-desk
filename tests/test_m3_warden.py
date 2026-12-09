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
