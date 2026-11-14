import pytest
from app.db.session import get_db
from app.main import app
from app.models.track import Track


@pytest.fixture
def catalog(client):
    with next(app.dependency_overrides[get_db]()) as db:
        for id, title, artist, genre in [
            ("track-001", "Midnight Train", "Alice", "rock"),
            ("track-002", "Sunrise", "Midnight Band", "jazz"),
            ("track-003", "100%_Real", "Alice", "rock"),
        ]:
            db.add(Track(
                id=id, title=title, artist=artist, genre=genre, album=None,
                duration_ms=200000, cover_url=None, audio_file="private.mp3",
                license="CC BY 4.0", license_url="https://example.org/license",
                source_url="https://example.org/source",
            ))
        db.commit()
    return client


@pytest.mark.parametrize("params,ids", [
    ({"q": "MIDNIGHT"}, ["track-001", "track-002"]),
    ({"q": "alice"}, ["track-001", "track-003"]),
    ({"genre": "jazz"}, ["track-002"]),
    ({"q": "midnight", "genre": "rock"}, ["track-001"]),
    ({"q": "%_"}, ["track-003"]),
    ({"q": "missing"}, []),
    ({"genre": "missing"}, []),
])
def test_search_and_filter(catalog, params, ids):
    response = catalog.get("/api/v1/tracks", params=params)
    assert response.status_code == 200
    body = response.json()
    assert [track["id"] for track in body["items"]] == ids
    assert body["total"] == len(ids)
    assert body["limit"] == 20
    assert body["offset"] == 0


def test_pagination_and_public_response(catalog):
    response = catalog.get("/api/v1/tracks", params={"genre": "rock", "limit": 1, "offset": 1},
                           headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["limit"] == 1
    assert body["offset"] == 1
    track = body["items"][0]
    assert track["id"] == "track-003"
    assert track["cover_url"] is None
    assert track["audio_url"] == "/api/v1/tracks/track-003/audio"
    assert "audio_file" not in track
    body = catalog.get("/api/v1/tracks", params={"offset": 100}).json()
    assert body["items"] == []
    assert body["total"] == 3


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"limit": "abc"}])
def test_invalid_pagination(client, params):
    response = client.get("/api/v1/tracks", params=params)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert isinstance(response.json()["error"]["details"], dict)


def test_empty_catalog(client):
    assert client.get("/api/v1/tracks").json() == {
        "items": [], "total": 0, "limit": 20, "offset": 0,
    }

def test_catalog_openapi_documents_contract_errors(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    responses = response.json()["paths"]["/api/v1/tracks"]["get"]["responses"]
    assert set(responses) == {"200", "400", "500"}