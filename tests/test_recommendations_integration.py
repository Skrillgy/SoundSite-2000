from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.import_tracks import import_tracks

POPULAR = "/api/v1/recommendations/popular"
SIMILAR = "/api/v1/tracks/source/similar"
EVENTS = "/api/v1/listening-events"


@pytest.fixture
def catalog(client, db_engine):
    rows = [
        ("source", "Nova", "pop", "Sky"),
        ("both", "Nova", "pop", "Sky"),
        ("a", "Nova", "jazz", None),
        ("Z", "Echo", "pop", "Sky"),
        ("genre", "Echo", "pop", None),
        ("album", "Echo", "folk", "Sky"),
        ("solo", "nova", "Pop", None),
    ]
    tracks = [
        {
            "id": key, "title": key, "artist": artist, "genre": genre, "album": album,
            "duration_ms": 100_000, "audio_file": f"audio/{key}.mp3",
            "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "source_url": f"https://example.org/{key}",
        }
        for key, artist, genre, album in rows
    ]
    with Session(db_engine) as db:
        assert import_tracks(db, tracks)["added"] == len(rows)
    return client


def check_page(client, url, expected, limit=20, offset=0):
    response = client.get(url, params={"limit": limit, "offset": offset})
    assert response.status_code == 200, response.text
    page = response.json()
    assert (page["total"], page["limit"], page["offset"]) == (len(expected), limit, offset)
    actual = [(item["track"]["id"], item["score"]) for item in page["items"]]
    assert actual == expected[offset:offset + limit]


def test_similar_after_import(catalog):
    expected = [("both", 6), ("Z", 3), ("a", 3), ("genre", 2), ("album", 1)]
    check_page(catalog, SIMILAR, expected)
    check_page(catalog, SIMILAR, expected, limit=2, offset=1)
    check_page(catalog, SIMILAR, expected, offset=5)


def test_similar_no_matches(catalog):
    check_page(catalog, "/api/v1/tracks/solo/similar", [])


def play(client, user, track_id, *, finish="completed", retry=False):
    headers = {"Authorization": f"Bearer {create_access_token(UUID(user['id']))}"}
    start = {
        "track_id": track_id, "playback_id": str(uuid4()), "event_id": str(uuid4()),
        "type": "start", "sequence": 0, "position_ms": 0, "listened_ms": 0,
    }
    assert client.post(EVENTS, headers=headers, json=start).status_code == 201
    elapsed = 80_000 if finish == "completed" else 20_000
    end = {
        **start, "type": finish, "event_id": str(uuid4()), "sequence": 1,
        "position_ms": elapsed, "listened_ms": elapsed,
    }
    assert client.post(EVENTS, headers=headers, json=end).status_code == 201
    if retry:
        assert client.post(EVENTS, headers=headers, json=end).status_code == 200


def test_popular_counts_playbacks_across_users(catalog, registered_user):
    second = catalog.post("/api/v1/auth/register", json={
        "email": "second@example.com", "password": "another-password",
    })
    assert second.status_code == 201
    play(catalog, registered_user, "a", retry=True)
    play(catalog, registered_user, "Z")
    play(catalog, registered_user, "solo")
    play(catalog, registered_user, "solo")
    play(catalog, second.json(), "solo")
    play(catalog, registered_user, "both", finish="stop")

    expected = [("solo", 3), ("Z", 1), ("a", 1)]
    check_page(catalog, POPULAR, expected)
    check_page(catalog, POPULAR, expected, limit=1, offset=1)
    check_page(catalog, POPULAR, expected, offset=3)


def test_popular_without_completions(catalog, registered_user):
    play(catalog, registered_user, "source", finish="stop")
    check_page(catalog, POPULAR, [])
