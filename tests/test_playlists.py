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


@pytest.fixture
def playlist_tracks_url(client, bearer_headers, db_engine):
    sample = Path(__file__).parent / "data" / "tracks_sample.json"
    with Session(db_engine) as db:
        import_tracks(db, json.loads(sample.read_text(encoding="utf-8")))
    playlist = _create_playlist(client, bearer_headers, "Музыка", False)
    return f"{URL}/{playlist['id']}/tracks"


def test_playlist_tracks_add_list_delete(client, bearer_headers, playlist_tracks_url):
    url = playlist_tracks_url
    headers = bearer_headers
    ids = ["track_003", "track-001", "track-002"]

    empty = client.get(url, headers=headers)
    assert empty.status_code == 200
    assert empty.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}

    for track_id in ids:
        response = client.post(url, json={"track_id": track_id}, headers=headers)
        assert response.status_code == 204
        assert response.content == b""

    response = client.get(url, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert [item["track"]["id"] for item in data["items"]] == ids
    assert [item["position"] for item in data["items"]] == [0, 1, 2]

    for item in data["items"]:
        card = client.get(f"/api/v1/tracks/{item['track']['id']}")
        assert card.status_code == 200
        assert item["track"] == card.json()

    page = client.get(url, params={"limit": 1, "offset": 1}, headers=headers)
    assert page.status_code == 200
    assert page.json() == {
        "items": [data["items"][1]], "total": 3, "limit": 1, "offset": 1,
    }

    beyond = client.get(url, params={"offset": 100}, headers=headers)
    assert beyond.status_code == 200
    assert beyond.json() == {"items": [], "total": 3, "limit": 20, "offset": 100}

    duplicate = client.post(url, json={"track_id": ids[0]}, headers=headers)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "TRACK_ALREADY_IN_PLAYLIST"

    for _ in range(2):
        deleted = client.delete(f"{url}/track-001", headers=headers)
        assert deleted.status_code == 204
        assert deleted.content == b""

    remaining = client.get(url, headers=headers).json()
    assert remaining["total"] == 2
    assert [item["track"]["id"] for item in remaining["items"]] == [ids[0], ids[2]]
    assert [item["position"] for item in remaining["items"]] == [0, 1]
    assert client.get("/api/v1/tracks/track-001").status_code == 200

@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
@pytest.mark.parametrize("is_public", [False, True])
def test_playlist_tracks_access(
    client, bearer_headers, playlist_tracks_url, method, is_public,
):
    url = playlist_tracks_url
    playlist_url = url.rsplit("/tracks", 1)[0]
    changed = client.patch(
        playlist_url,
        json={"is_public": is_public},
        headers=bearer_headers,
    )
    assert changed.status_code == 200

    other = client.post(
        "/api/v1/auth/register",
        json={"email": "listener@example.com", "password": "correct-password"},
    )
    assert other.status_code == 201
    token = create_access_token(UUID(other.json()["id"]))
    other_headers = {"Authorization": f"Bearer {token}"}

    def request(headers=None):
        target = f"{url}/track-001" if method == "DELETE" else url
        kwargs = {"json": {"track_id": "track-001"}} if method == "POST" else {}
        return client.request(method, target, headers=headers, **kwargs)

    invalid = request({"Authorization": "Bearer invalid"})
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "UNAUTHORIZED"

    guest = request()
    if method == "GET":
        assert guest.status_code == (200 if is_public else 404)
        if not is_public:
            assert guest.json()["error"]["code"] == "PLAYLIST_NOT_FOUND"
    else:
        assert guest.status_code == 401
        assert guest.json()["error"]["code"] == "UNAUTHORIZED"

    stranger = request(other_headers)
    if not is_public:
        assert stranger.status_code == 404
        assert stranger.json()["error"]["code"] == "PLAYLIST_NOT_FOUND"
    elif method == "GET":
        assert stranger.status_code == 200
    else:
        assert stranger.status_code == 403
        assert stranger.json()["error"]["code"] == "FORBIDDEN"

    unchanged = client.get(url, headers=bearer_headers)
    assert unchanged.status_code == 200
    assert unchanged.json()["total"] == 0

    owner = request(bearer_headers)
    assert owner.status_code == (200 if method == "GET" else 204)
    if method != "GET":
        assert owner.content == b""


@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_playlist_tracks_unknown_track(
    client, bearer_headers, playlist_tracks_url, method,
):
    url = playlist_tracks_url
    if method == "POST":
        response = client.post(
            url, json={"track_id": "missing-track"}, headers=bearer_headers,
        )
    else:
        response = client.delete(f"{url}/missing-track", headers=bearer_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRACK_NOT_FOUND"
    assert client.get(url, headers=bearer_headers).json()["total"] == 0


@pytest.mark.parametrize("method", ["POST", "DELETE"])
@pytest.mark.parametrize("track_id", ["bad id!", "трек", "a" * 129])
def test_playlist_tracks_invalid_track_id(
    client, bearer_headers, playlist_tracks_url, method, track_id,
):
    url = playlist_tracks_url
    if method == "POST":
        response = client.post(
            url, json={"track_id": track_id}, headers=bearer_headers,
        )
    else:
        response = client.delete(f"{url}/{track_id}", headers=bearer_headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("params", [
    {"limit": 0},
    {"limit": 101},
    {"offset": -1},
    {"limit": "abc"},
    {"offset": "abc"},
])
def test_playlist_tracks_invalid_pagination(
    client, bearer_headers, playlist_tracks_url, params,
):
    response = client.get(
        playlist_tracks_url, params=params, headers=bearer_headers,
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_playlist_tracks_missing_playlist(client, bearer_headers, method):
    url = f"{URL}/{UUID(int=0)}/tracks"
    if method == "DELETE":
        url += "/track-001"
    kwargs = {"json": {"track_id": "track-001"}} if method == "POST" else {}
    response = client.request(method, url, headers=bearer_headers, **kwargs)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PLAYLIST_NOT_FOUND"


@pytest.fixture
def filled_playlist_tracks_url(client, bearer_headers, playlist_tracks_url):
    for track_id in ["track-001", "track-002", "track_003"]:
        response = client.post(
            playlist_tracks_url, json={"track_id": track_id}, headers=bearer_headers,
        )
        assert response.status_code == 204
    return playlist_tracks_url


def test_reorder_playlist_tracks(client, bearer_headers, filled_playlist_tracks_url):
    url = filled_playlist_tracks_url
    order = ["track-002", "track_003", "track-001"]
    response = client.put(
        f"{url}/order", json={"track_ids": order}, headers=bearer_headers,
    )
    assert response.status_code == 204
    assert response.content == b""

    result = client.get(url, headers=bearer_headers)
    assert result.status_code == 200
    data = result.json()
    assert data["total"] == 3
    assert [item["track"]["id"] for item in data["items"]] == order
    assert [item["position"] for item in data["items"]] == [0, 1, 2]
    page = client.get(url, params={"limit": 1, "offset": 1}, headers=bearer_headers)
    assert page.status_code == 200
    assert page.json() == {
        "items": [data["items"][1]], "total": 3, "limit": 1, "offset": 1,
    }

    repeated = client.put(
        f"{url}/order", json={"track_ids": order}, headers=bearer_headers,
    )
    assert repeated.status_code == 204
    assert client.get(url, headers=bearer_headers).json() == data


@pytest.mark.parametrize("order", [
    ["track-001", "track-001", "track_003"],
    ["track-002", "track-001"],
    ["track-002", "track_003", "missing-track"],
    ["track-002", "track_003", "track-001", "missing-track"],
    [],
])
def test_reorder_rejects_invalid_order(
    client, bearer_headers, filled_playlist_tracks_url, order,
):
    url = filled_playlist_tracks_url
    before = client.get(url, headers=bearer_headers).json()
    playlist_url = url.rsplit("/tracks", 1)[0]
    detail_before = client.get(playlist_url, headers=bearer_headers).json()
    response = client.put(
        f"{url}/order", json={"track_ids": order}, headers=bearer_headers,
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_PLAYLIST_ORDER"
    after = client.get(url, headers=bearer_headers)
    assert after.status_code == 200
    assert after.json() == before
    assert client.get(playlist_url, headers=bearer_headers).json() == detail_before


def test_reorder_empty_playlist(client, bearer_headers, playlist_tracks_url):
    response = client.put(
        f"{playlist_tracks_url}/order",
        json={"track_ids": []}, headers=bearer_headers,
    )
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(playlist_tracks_url, headers=bearer_headers).json() == {
        "items": [], "total": 0, "limit": 20, "offset": 0,
    }


@pytest.mark.parametrize("is_public", [False, True])
def test_reorder_access(
    client, bearer_headers, filled_playlist_tracks_url, is_public,
):
    url = filled_playlist_tracks_url
    changed = client.patch(
        url.rsplit("/tracks", 1)[0],
        json={"is_public": is_public}, headers=bearer_headers,
    )
    assert changed.status_code == 200
    other = client.post(
        "/api/v1/auth/register",
        json={"email": "other-listener@example.com", "password": "correct-password"},
    )
    assert other.status_code == 201
    token = create_access_token(UUID(other.json()["id"]))
    before = client.get(url, headers=bearer_headers).json()
    payload = {"track_ids": ["track_003", "track-002", "track-001"]}
    for headers, status_code, code in [
        ({}, 401, "UNAUTHORIZED"),
        ({"Authorization": "Bearer invalid"}, 401, "UNAUTHORIZED"),
        ({"Authorization": f"Bearer {token}"},
         403 if is_public else 404,
         "FORBIDDEN" if is_public else "PLAYLIST_NOT_FOUND"),
    ]:
        response = client.put(f"{url}/order", json=payload, headers=headers)
        assert response.status_code == status_code
        assert response.json()["error"]["code"] == code
        assert client.get(url, headers=bearer_headers).json() == before

    owner = client.put(f"{url}/order", json=payload, headers=bearer_headers)
    assert owner.status_code == 204
    assert owner.content == b""


@pytest.mark.parametrize("payload", [
    {}, {"track_ids": None}, {"track_ids": "track-001"},
    {"track_ids": [1]}, {"track_ids": [None]},
])
def test_reorder_invalid_payload(
    client, bearer_headers, filled_playlist_tracks_url, payload,
):
    url = filled_playlist_tracks_url
    before = client.get(url, headers=bearer_headers).json()
    response = client.put(f"{url}/order", json=payload, headers=bearer_headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(url, headers=bearer_headers).json() == before


def test_reorder_missing_playlist(client, bearer_headers):
    response = client.put(
        f"{URL}/{UUID(int=0)}/tracks/order",
        json={"track_ids": []}, headers=bearer_headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PLAYLIST_NOT_FOUND"


def test_reorder_isolates_playlists_and_preserves_editing(
    client, bearer_headers, filled_playlist_tracks_url,
):
    url = filled_playlist_tracks_url
    other = _create_playlist(client, bearer_headers, "Другой", False)
    other_url = f"{URL}/{other['id']}/tracks"
    response = client.post(
        other_url, json={"track_id": "track-001"}, headers=bearer_headers,
    )
    assert response.status_code == 204
    other_before = client.get(other_url, headers=bearer_headers).json()
    response = client.put(
        f"{url}/order", headers=bearer_headers,
        json={"track_ids": ["track_003", "track-001", "track-002"]},
    )
    assert response.status_code == 204
    assert client.get(other_url, headers=bearer_headers).json() == other_before
    assert client.delete(f"{url}/track-001", headers=bearer_headers).status_code == 204
    response = client.post(
        url, json={"track_id": "track-001"}, headers=bearer_headers,
    )
    assert response.status_code == 204
    items = client.get(url, headers=bearer_headers).json()["items"]
    assert [item["track"]["id"] for item in items] == ["track_003", "track-002", "track-001"]
    assert [item["position"] for item in items] == [0, 1, 2]


def test_playlist_tracks_openapi_contract(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]

    cases = [
        ("/{playlist_id}/tracks", "get", {"200", "400", "401", "404"}),
        ("/{playlist_id}/tracks", "post", {"204", "400", "401", "403", "404", "409"}),
        ("/{playlist_id}/tracks/{track_id}", "delete", {"204", "400", "401", "403", "404"}),
        ("/{playlist_id}/tracks/order", "put", {"204", "400", "401", "403", "404"}),
    ]

    for suffix, method, expected in cases:
        operation = paths[URL + suffix][method]
        assert expected <= set(operation["responses"])
        assert "422" not in operation["responses"]
        assert {"HTTPBearer": []} in operation["security"]
        assert ({} in operation["security"]) == (method == "get")