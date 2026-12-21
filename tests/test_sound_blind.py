
import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.import_tracks import import_tracks
from app.models.listening import ListeningEvent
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


def test_sound_blind_listening_and_history_integration(
    client, sound_blind_catalog, access_token, db_engine,
):
    headers = bearer(access_token)
    history_url = "/api/v1/users/me/history"
    events_url = "/api/v1/listening-events"
    popular_url = "/api/v1/recommendations/popular"

    def history():
        response = client.get(history_url, headers=headers)
        assert response.status_code == 200
        return response.json()["items"]

    def next_track(previous=None):
        params = {"exclude_track_id": previous} if previous else {}
        response = client.get(URL, headers=headers, params=params)
        assert response.status_code == 200
        return response.json()

    def send(payload):
        first = client.post(events_url, headers=headers, json=payload)
        assert first.status_code == 201
        assert first.json()["accepted"] is True
        snapshot = history()
        retry = client.post(events_url, headers=headers, json=payload)
        assert retry.status_code == 200
        assert retry.json() == first.json()
        assert history() == snapshot

    first = next_track()
    assert history() == []
    assert client.get(f"/api/v1/tracks/{first['track_id']}", headers=headers).status_code == 200
    assert client.get(first["audio_url"], headers=headers).status_code == 200
    assert history() == []

    previous = None
    for selected, final_type in ((first, "stop"), (None, "completed"), (None, "stop")):
        before = history()
        track = selected or next_track(previous)
        assert track["track_id"] != previous
        assert history() == before
        playback_id = str(uuid4())
        payload = {"playback_id": playback_id, "track_id": track["track_id"]}
        for sequence, event_type, listened in (
            (0, "start", 0),
            (1, "progress", 10_000),
            (2, final_type, (4 * track["duration_ms"] + 4) // 5 if final_type == "completed" else 15_000),
        ):
            send({
                **payload, "event_id": str(uuid4()), "type": event_type,
                "sequence": sequence, "position_ms": listened, "listened_ms": listened,
            })
            item = next(row for row in history() if row["playback_id"] == playback_id)
            assert item["track"]["id"] == track["track_id"]
            assert item["last_event_type"] == event_type
            assert item["listened_ms"] == listened
            assert item["is_closed"] == (sequence == 2)
            assert item["is_completed"] == (event_type == "completed")
            assert len(history()) == len(before) + 1
            if event_type == "progress":
                snapshot = history()
                assert client.get(f"/api/v1/tracks/{track['track_id']}").status_code == 200
                assert history() == snapshot
        previous = track["track_id"]

    items = history()
    assert len({item["playback_id"] for item in items}) == 3
    completed = next(item for item in items if item["is_completed"])
    popular = client.get(popular_url)
    assert popular.status_code == 200
    assert [(item["track"]["id"], item["score"]) for item in popular.json()["items"]] == [
        (completed["track"]["id"], 1),
    ]
    with Session(db_engine) as db:
        events = db.scalars(select(ListeningEvent)).all()
        assert len(events) == 9
        assert len({event.event_id for event in events}) == 9
