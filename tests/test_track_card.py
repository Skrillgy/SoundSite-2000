import json
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.import_tracks import import_tracks

URL = "/api/v1/tracks"
SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"


@pytest.fixture
def catalog(client, db_engine):
    rows = json.loads(SAMPLE.read_text(encoding="utf-8"))
    with Session(db_engine) as db:
        import_tracks(db, rows)
    return client


def test_known_track_returns_card(catalog):
    response = catalog.get(f"{URL}/track-001")

    assert response.status_code == 200
    assert response.json() == {
        "id": "track-001",
        "title": "Morning Light",
        "artist": "Test Artist",
        "album": "First Album",
        "genre": "rock",
        "duration_ms": 200000,
        "cover_url": "/covers/track-001.jpg",
        "audio_url": "/api/v1/tracks/track-001/audio",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_url": "https://example.org/music/track-001",
    }


def test_track_without_cover_has_null_cover_url(catalog):
    response = catalog.get(f"{URL}/track-002")

    assert response.status_code == 200
    card = response.json()
    assert "cover_url" in card
    assert card["cover_url"] is None


def test_card_ignores_authorization(catalog):
    response = catalog.get(
        f"{URL}/track_003", headers={"Authorization": "Bearer invalid-token"}
    )

    assert response.status_code == 200
    assert response.json()["id"] == "track_003"


def test_unknown_track_returns_404(catalog):
    response = catalog.get(f"{URL}/track-999")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "TRACK_NOT_FOUND", "message": "Трек не найден", "details": {}}
    }


@pytest.mark.parametrize("track_id", ["bad id!", "трек-1", "a" * 129])
def test_invalid_track_id_returns_400(client, track_id):
    response = client.get(f"{URL}/{track_id}")

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "path.track_id" in error["details"]
