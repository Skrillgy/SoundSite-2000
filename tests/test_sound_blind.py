
import json
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.import_tracks import import_tracks
from tests.conftest import CREDENTIALS

URL = "/api/v1/sound-blind/next"
SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"


@pytest.fixture
def sound_blind_catalog(db_engine, tmp_path, monkeypatch):
    root = tmp_path / "audio"
    root.mkdir()

    rows = json.loads(SAMPLE.read_text(encoding="utf-8"))

    for track_id in ("track-001", "track-002", "track_003"):
        (root / f"{track_id}.mp3").write_bytes(b"test audio")

    monkeypatch.setattr(get_settings(), "audio_root", root)

    with Session(db_engine) as db:
        import_tracks(db, rows)

    return root


@pytest.fixture
def access_token(client, registered_user):
    response = client.post("/api/v1/auth/login", json=CREDENTIALS)
    assert response.status_code == 200
    return response.json()["access_token"]


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_sound_blind_requires_authorization(client, sound_blind_catalog):
    response = client.get(URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_sound_blind_returns_available_track(
    client, sound_blind_catalog, access_token,
):
    response = client.get(URL, headers=bearer(access_token))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"

    data = response.json()
    assert data["track_id"] in {"track-001", "track-002", "track_003"}
    assert data["audio_url"] == (
        f"/api/v1/tracks/{data['track_id']}/audio"
    )
    assert data["duration_ms"] > 0
    assert "title" not in data
    assert "artist" not in data


def test_sound_blind_excludes_previous_track(
    client, sound_blind_catalog, access_token,
):
    response = client.get(
        URL,
        params={"exclude_track_id": "track-001"},
        headers=bearer(access_token),
    )

    assert response.status_code == 200
    assert response.json()["track_id"] in {"track-002", "track_003"}


def test_sound_blind_returns_no_tracks_when_audio_is_missing(
    client, sound_blind_catalog, access_token,
):
    for audio_file in sound_blind_catalog.iterdir():
        audio_file.unlink()

    response = client.get(URL, headers=bearer(access_token))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SOUND_BLIND_NO_TRACKS"


@pytest.mark.parametrize(
    "track_id",
    ["", "bad id!", "a" * 129],
)
def test_sound_blind_rejects_invalid_exclude_track_id(
    client, sound_blind_catalog, access_token, track_id,
):
    response = client.get(
        URL,
        params={"exclude_track_id": track_id},
        headers=bearer(access_token),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"