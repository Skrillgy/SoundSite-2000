import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.import_tracks import import_tracks
from tests.test_listening_events import bearer

URL = "/api/v1/recommendations/popular"
EVENTS_URL = "/api/v1/listening-events"
SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"


@pytest.fixture
def catalog(db_engine):
    with Session(db_engine) as db:
        import_tracks(db, json.loads(SAMPLE.read_text(encoding="utf-8")))


def start_playback(client, headers, track_id):
    payload = {
        "event_id": str(uuid4()),
        "playback_id": str(uuid4()),
        "track_id": track_id,
        "type": "start",
        "sequence": 0,
        "position_ms": 0,
        "listened_ms": 0,
    }
    assert client.post(EVENTS_URL, json=payload, headers=headers).status_code == 201
    return payload


def event(start, event_type, listened_ms):
    return {
        **start, "event_id": str(uuid4()), "type": event_type,
        "sequence": 1, "position_ms": listened_ms, "listened_ms": listened_ms,
    }


def test_popular_tracks_empty(client, catalog):
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_popularity_counts_only_accepted_completions(client, catalog, registered_user):
    headers = bearer(registered_user)
    start = start_playback(client, headers, "track-001")
    too_short = event(start, "completed", 159_999)
    rejected = client.post(EVENTS_URL, json=too_short, headers=headers)
    assert rejected.status_code == 400
    assert rejected.json()["error"]["code"] == "COMPLETION_THRESHOLD_NOT_REACHED"

    stopped = start_playback(client, headers, "track-002")
    assert client.post(EVENTS_URL, json=event(stopped, "stop", 50_000), headers=headers).status_code == 201
    progress = start_playback(client, headers, "track_003")
    assert client.post(EVENTS_URL, json=event(progress, "progress", 200_000), headers=headers).status_code == 201
    assert client.get(URL).json()["items"] == []

    completed = event(start, "completed", 160_000)
    assert client.post(EVENTS_URL, json=completed, headers=headers).status_code == 201
    page = client.get(URL).json()
    track = client.get("/api/v1/tracks/track-001").json()
    assert page == {
        "items": [{"track": track, "score": 1}],
        "total": 1, "limit": 20, "offset": 0,
    }
    assert client.post(EVENTS_URL, json=completed, headers=headers).status_code == 200
    assert client.post(
        EVENTS_URL, json={**completed, "event_id": str(uuid4())}, headers=headers,
    ).status_code == 409
    assert client.get(URL).json() == page


def test_popular_tracks_sort_and_paginate(client, catalog, registered_user):
    owner = bearer(registered_user)
    other = client.post("/api/v1/auth/register", json={
        "email": "popular-listener@example.com", "password": "correct-password",
    })
    assert other.status_code == 201
    second = bearer(other.json())

    for track_id, duration, headers in (
        ("track_003", 240_000, owner),
        ("track-002", 185_000, second),
        ("track-001", 200_000, owner),
        ("track-002", 185_000, owner),
        ("track-002", 185_000, owner),
    ):
        start = start_playback(client, headers, track_id)
        assert client.post(
            EVENTS_URL, json=event(start, "completed", duration), headers=headers,
        ).status_code == 201

    full = client.get(URL)
    assert full.status_code == 200
    data = full.json()
    assert data["total"] == 3
    assert [(item["track"]["id"], item["score"]) for item in data["items"]] == [
        ("track-002", 3), ("track-001", 1), ("track_003", 1),
    ]
    for offset in (0, 1, 2, 3, 10**30):
        response = client.get(URL, params={"limit": 1, "offset": offset})
        assert response.status_code == 200
        assert response.json() == {
            "items": data["items"][offset:offset + 1], "total": 3, "limit": 1, "offset": offset,
        }


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"limit": "abc"}, {"offset": -1}, {"offset": "abc"},
])
def test_popular_tracks_validate_pagination(client, params):
    response = client.get(URL, params=params)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"

def test_popular_tracks_ignores_authorization(client, catalog):
    response = client.get(
        URL,
        headers={"Authorization": "Bearer invalid-token"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 0,
        "limit": 20,
        "offset": 0
    }


def test_popular_tracks_openapi(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert URL in paths
    assert "/api/v1/tracks/popular" not in paths

    operation = paths[URL]["get"]

    assert "200" in operation["responses"]
    assert "400" in operation["responses"]
    assert "422" not in operation["responses"]
    assert not operation.get("security")