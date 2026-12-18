import pytest
from sqlalchemy.orm import Session

from app.models.track import Track

URL = "/api/v1/tracks"


@pytest.fixture
def catalog(client, db_engine):
    rows = [
        ("source", "Artist", "rock", "Album"),
        ("full-match", "Artist", "rock", "Album"),
        ("artist-genre", "Artist", "rock", "Other"),
        ("z-genre-album", "Other", "rock", "Album"),
        ("a-artist", "Artist", "jazz", None),
        ("A-artist", "Artist", "jazz", None),
        ("genre-only", "Other", "rock", None),
        ("album-only", "Other", "jazz", "Album"),
        ("different-case", "artist", "Rock", "album"),
        ("null-fields", "", "", None),
        ("empty-fields", "", "", ""),
        ("other-empty-fields", "", "", ""),
        ("other-null-fields", "", "", None)
    ]

    with Session(db_engine) as db:
        db.add_all(
            Track(
                id=track_id,
                title=track_id,
                artist=artist,
                genre=genre,
                album=album,
                duration_ms=180_000,
                cover_url=None,
                audio_file=f"audio/{track_id}.mp3",
                license="CC BY 4.0",
                license_url="https://creativecommons.org/licenses/by/4.0/",
                source_url=f"https://example.org/music/{track_id}"
            )
            for track_id, artist, genre, album in rows
        )
        db.commit()

    return client


def test_similar_tracks_score_and_order(catalog):
    response = catalog.get(f"{URL}/source/similar")

    assert response.status_code == 200
    page = response.json()
    assert (page["total"], page["limit"], page["offset"]) == (7, 20, 0)
    assert [(item["track"]["id"], item["score"]) for item in page["items"]] == [
        ("full-match", 6),
        ("artist-genre", 5),
        ("A-artist", 3),
        ("a-artist", 3),
        ("z-genre-album", 3),
        ("genre-only", 2),
        ("album-only", 1)
    ]
    assert page["items"][0]["track"] == catalog.get(f"{URL}/full-match").json()


def test_similar_tracks_pagination_ignores_authorization(catalog):
    response = catalog.get(
        f"{URL}/source/similar",
        params={"limit": 2, "offset": 3},
        headers={"Authorization": "Bearer invalid-token"}
    )

    assert response.status_code == 200
    page = response.json()
    assert (page["total"], page["limit"], page["offset"]) == (7, 2, 3)
    assert [item["track"]["id"] for item in page["items"]] == [
        "a-artist",
        "z-genre-album"
    ]


@pytest.mark.parametrize("track_id", ["null-fields", "empty-fields"])
def test_empty_values_do_not_count_as_matches(catalog, track_id):
    response = catalog.get(f"{URL}/{track_id}/similar")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


@pytest.mark.parametrize("offset", [7, 10**30])
def test_similar_tracks_page_past_end(catalog, offset):
    response = catalog.get(f"{URL}/source/similar", params={"offset": offset})

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total": 7,
        "limit": 20,
        "offset": offset
    }


def test_similar_tracks_returns_404_for_missing_source(client):
    response = client.get(f"{URL}/unknown/similar")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRACK_NOT_FOUND"


@pytest.mark.parametrize(
    ("track_id", "params", "field"),
    [
        ("source", {"limit": 0}, "query.limit"),
        ("source", {"limit": 101}, "query.limit"),
        ("source", {"limit": "abc"}, "query.limit"),
        ("source", {"offset": -1}, "query.offset"),
        ("source", {"offset": "abc"}, "query.offset"),
        ("bad.id", {}, "path.track_id")
    ]
)
def test_similar_tracks_rejects_invalid_parameters(client, track_id, params, field):
    response = client.get(f"{URL}/{track_id}/similar", params=params)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert field in error["details"]