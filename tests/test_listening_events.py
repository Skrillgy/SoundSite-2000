import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.import_tracks import import_tracks
from app.models.listening import ListeningEvent, Playback

URL = "/api/v1/listening-events"
SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"


def bearer(user):
    return {"Authorization": f"Bearer {create_access_token(UUID(user['id']))}"}


@pytest.fixture
def payload(db_engine):
    with Session(db_engine) as db:
        import_tracks(db, json.loads(SAMPLE.read_text(encoding="utf-8")))
    return {
        "event_id": str(uuid4()), "playback_id": str(uuid4()), "track_id": "track-001",
        "type": "start", "sequence": 0, "position_ms": 0, "listened_ms": 0,
    }


def test_listening_start_saves_event_and_accepts_replay(client, db_engine, registered_user, payload):
    headers = bearer(registered_user)
    expected = {
        "event_id": payload["event_id"], "playback_id": payload["playback_id"], "accepted": True,
    }
    first = client.post(URL, json=payload, headers=headers)
    assert first.status_code == 201
    assert first.json() == expected

    retry = client.post(URL, json=payload, headers=headers)
    assert retry.status_code == 200
    assert retry.json() == expected

    with Session(db_engine) as db:
        playback = db.scalars(select(Playback)).one()
        event = db.scalars(select(ListeningEvent)).one()
        assert playback.id == UUID(payload["playback_id"]) == event.playback_id
        assert playback.user_id == UUID(registered_user["id"])
        assert playback.track_id == payload["track_id"]
        assert event.event_id == UUID(payload["event_id"])
        assert (event.type, event.sequence, event.position_ms, event.listened_ms) == ("start", 0, 0, 0)


@pytest.mark.parametrize("changes", [
    {"type": "progress"}, {"sequence": 1}, {"position_ms": -1}, {"listened_ms": 1},
    {"sequence": False}, {"position_ms": "0"}, {"event_id": "bad"}, {"track_id": "invalid/id"},
])
def test_listening_start_validates_payload(client, registered_user, payload, changes):
    response = client.post(URL, json={**payload, **changes}, headers=bearer(registered_user))
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_listening_start_requires_bearer_and_existing_track(client, registered_user, payload):
    assert client.post(URL, json=payload).status_code == 401
    response = client.post(
        URL, json={**payload, "track_id": "unknown"}, headers=bearer(registered_user),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRACK_NOT_FOUND"


def test_listening_start_rejects_conflicting_identifiers(client, registered_user, payload, db_engine):
    headers = bearer(registered_user)
    assert client.post(URL, json=payload, headers=headers).status_code == 201
    other = client.post("/api/v1/auth/register", json={
        "email": "second-listener@example.com", "password": "correct-password",
    })
    assert other.status_code == 201
    for changes, request_headers in (
        ({"playback_id": str(uuid4())}, headers),
        ({"event_id": str(uuid4())}, headers),
        ({"track_id": "track-002"}, headers),
        ({}, bearer(other.json())),
    ):
        response = client.post(URL, json={**payload, **changes}, headers=request_headers)
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "LISTENING_EVENT_CONFLICT"
    with Session(db_engine) as db:
        assert db.scalars(select(Playback)).one().id == UUID(payload["playback_id"])
        assert db.scalars(select(ListeningEvent)).one().event_id == UUID(payload["event_id"])
