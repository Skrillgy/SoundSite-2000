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
        import_tracks(db, reversed(rows))
    return client


def test_catalog_is_public_and_uses_default_pagination(catalog):
    response = catalog.get(URL)

    assert response.status_code == 200
    page = response.json()
    assert (page["total"], page["limit"], page["offset"]) == (3, 20, 0)
    assert [track["id"] for track in page["items"]] == [
        "track-001",
        "track-002",
        "track_003",
    ]
    assert page["items"][1] == {
        "id": "track-002",
        "title": "Night Drive",
        "artist": "Test Artist",
        "album": None,
        "genre": "electronic",
        "duration_ms": 185000,
        "cover_url": None,
        "audio_url": "/api/v1/tracks/track-002/audio",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_url": "https://example.org/music/track-002",
    }


def test_catalog_ignores_authorization_and_returns_requested_page(catalog):
    response = catalog.get(
        URL,
        params={"limit": 1, "offset": 1},
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 200
    page = response.json()
    assert (page["total"], page["limit"], page["offset"]) == (3, 1, 1)
    assert [track["id"] for track in page["items"]] == ["track-002"]


@pytest.mark.parametrize("offset", [3, 100, 10**30])
def test_offset_at_or_past_end_returns_empty_page(catalog, offset):
    response = catalog.get(URL, params={"limit": 100, "offset": offset})

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 3,
        "limit": 100,
        "offset": offset,
    }


def test_empty_catalog(client):
    response = client.get(URL)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


@pytest.mark.parametrize(
    ("parameter", "value"),
    [("limit", 0), ("limit", 101), ("limit", "abc"), ("offset", -1), ("offset", "abc")],
)
def test_invalid_pagination_returns_400(client, parameter, value):
    response = client.get(URL, params={parameter: value})

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert f"query.{parameter}" in error["details"]