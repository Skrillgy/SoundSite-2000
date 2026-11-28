import json
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.import_tracks import import_tracks
from app.models.playlist import PlaylistTrack

URL = "/api/v1/playlists"


@pytest.fixture
def bearer_headers(registered_user):
    token = create_access_token(UUID(registered_user["id"]))
    return {"Authorization": f"Bearer {token}"}


def test_create_playlist(client, registered_user, bearer_headers):
    response = client.post(
        URL,
        json={"name": "Для работы", "is_public": False},
        headers=bearer_headers
    )

    assert response.status_code == 201
    data = response.json()
    assert str(UUID(data["id"])) == data["id"]
    assert data["owner_id"] == registered_user["id"]
    assert data["name"] == "Для работы"
    assert data["is_public"] is False
    assert data["track_count"] == 0
    assert data["created_at"].endswith("Z")
    assert data["updated_at"].endswith("Z")


def test_create_playlist_rejects_blank_name(client, bearer_headers):
    response = client.post(
        URL,
        json={"name": "   ", "is_public": False},
        headers=bearer_headers
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_create_playlist_requires_bearer_token(client):
    response = client.post(
        URL,
        json={"name": "Для работы", "is_public": False}
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"

def _create_playlist(client, headers, name, is_public):
    response = client.post(URL, json={"name": name, "is_public": is_public}, headers=headers)
    assert response.status_code == 201
    return response.json()


def test_list_playlists_returns_only_owned_playlists(client, bearer_headers):
    private = _create_playlist(client, bearer_headers, "Свой приватный", False)
    public = _create_playlist(client, bearer_headers, "Свой публичный", True)
    other = client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "password": "correct-password"}
    )
    assert other.status_code == 201
    other_token = create_access_token(UUID(other.json()["id"]))
    other_headers = {"Authorization": f"Bearer {other_token}"}
    _create_playlist(client, other_headers, "Чужой публичный", True)
    _create_playlist(client, other_headers, "Чужой приватный", False)

    response = client.get(URL, headers=bearer_headers)

    assert response.status_code == 200
    data = response.json()
    assert (data["total"], data["limit"], data["offset"]) == (2, 20, 0)
    assert {item["id"]: item for item in data["items"]} == {
        private["id"]: private,
        public["id"]: public
    }


def test_list_playlists_paginates(client, bearer_headers):
    _create_playlist(client, bearer_headers, "Первый", False)
    _create_playlist(client, bearer_headers, "Второй", True)
    full = client.get(URL, headers=bearer_headers)
    assert full.status_code == 200
    items = full.json()["items"]
    assert len(items) == 2

    for offset in (0, 1, 2, 10**30):
        response = client.get(URL, params={"limit": 1, "offset": offset}, headers=bearer_headers)
        assert response.status_code == 200
        assert response.json() == {
            "items": items[offset:offset + 1],
            "total": 2,
            "limit": 1,
            "offset": offset
        }


def test_list_playlists_counts_tracks(client, bearer_headers, db_engine):
    playlist = _create_playlist(client, bearer_headers, "С треком", False)
    sample = Path(__file__).parent / "data" / "tracks_sample.json"
    with Session(db_engine) as db:
        import_tracks(db, json.loads(sample.read_text(encoding="utf-8")))
        db.add(PlaylistTrack(playlist_id=UUID(playlist["id"]), track_id="track-001", position=0))
        db.commit()

    response = client.get(URL, headers=bearer_headers)

    assert response.status_code == 200
    assert response.json()["items"] == [{**playlist, "track_count": 1}]


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"limit": "abc"}, {"offset": -1}, {"offset": "abc"}]
)
def test_list_playlists_rejects_invalid_pagination(client, bearer_headers, params):
    response = client.get(URL, params=params, headers=bearer_headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_list_playlists_requires_bearer_token(client):
    response = client.get(URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_playlist_detail_update_and_delete(client, bearer_headers, db_engine):
    playlist = _create_playlist(client, bearer_headers, "Исходное название", False)
    playlist_id = UUID(playlist["id"])
    url = f"{URL}/{playlist_id}"
    sample = Path(__file__).parent / "data" / "tracks_sample.json"
    with db_engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    with Session(db_engine) as db:
        import_tracks(db, json.loads(sample.read_text(encoding="utf-8")))
        db.add(PlaylistTrack(playlist_id=playlist_id, track_id="track-001", position=0))
        db.commit()

    response = client.get(url, headers=bearer_headers)
    assert response.status_code == 200
    assert response.json() == {**playlist, "track_count": 1}

    renamed = client.patch(url, headers=bearer_headers, json={"name": " Новое название "})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Новое название"
    assert renamed.json()["is_public"] is False
    assert renamed.json()["track_count"] == 1

    published = client.patch(url, headers=bearer_headers, json={"is_public": True})
    assert published.status_code == 200
    guest = client.get(url)
    assert guest.status_code == 200
    assert guest.json() == {**renamed.json(), "is_public": True,
                            "updated_at": published.json()["updated_at"]}

    deleted = client.delete(url, headers=bearer_headers)
    assert deleted.status_code == 204
    assert deleted.content == b""
    missing = client.get(url, headers=bearer_headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "PLAYLIST_NOT_FOUND"
    with Session(db_engine) as db:
        assert db.get(PlaylistTrack, (playlist_id, "track-001")) is None


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_playlist_detail_access(client, bearer_headers, method):
    public = _create_playlist(client, bearer_headers, "Публичный", True)
    private = _create_playlist(client, bearer_headers, "Приватный", False)
    other = client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "password": "correct-password"},
    )
    assert other.status_code == 201
    token = create_access_token(UUID(other.json()["id"]))
    other_headers = {"Authorization": f"Bearer {token}"}
    kwargs = {"json": {"name": "Изменение"}} if method == "PATCH" else {}

    def request(playlist_id, headers=None):
        return client.request(method, f"{URL}/{playlist_id}", headers=headers, **kwargs)

    for playlist_id in (private["id"], str(UUID(int=0))):
        response = request(playlist_id, other_headers)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "PLAYLIST_NOT_FOUND"

    assert request(public["id"], {"Authorization": "Bearer invalid"}).status_code == 401
    if method == "GET":
        assert request(public["id"], other_headers).status_code == 200
        assert request(private["id"]).status_code == 404
    else:
        assert request(public["id"], other_headers).status_code == 403
        assert request(public["id"]).status_code == 401


@pytest.mark.parametrize("payload", [{"name": " "}, {"name": None}, {"is_public": "true"},
                                     {"is_public": None}])
def test_update_playlist_rejects_invalid_fields(client, bearer_headers, payload):
    playlist = _create_playlist(client, bearer_headers, "Исходное название", False)
    response = client.patch(f"{URL}/{playlist['id']}", headers=bearer_headers, json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
