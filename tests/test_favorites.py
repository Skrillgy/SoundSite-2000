import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.import_tracks import import_tracks
from app.models.favorite import Favorite
from tests.conftest import CREDENTIALS

URL = "/api/v1/users/me/favorites"
SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"
OTHER_CREDENTIALS = {"email": "other@example.com", "password": "correct-password"}


@pytest.fixture
def bearer_headers(registered_user):
    token = create_access_token(UUID(registered_user["id"]))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def catalog(db_engine):
    with Session(db_engine) as db:
        import_tracks(db, json.loads(SAMPLE.read_text(encoding="utf-8")))


def _add(client, headers, track_id):
    response = client.put(f"{URL}/{track_id}", headers=headers)
    assert response.status_code == 204
    assert response.content == b""
    return response


def _other_user_headers(client):
    response = client.post("/api/v1/auth/register", json=OTHER_CREDENTIALS)
    assert response.status_code == 201
    token = create_access_token(UUID(response.json()["id"]))
    return {"Authorization": f"Bearer {token}"}


def assert_unauthorized(response):
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_empty_favorites(client, bearer_headers):
    response = client.get(URL, headers=bearer_headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_add_list_and_delete_favorite(client, catalog, bearer_headers):
    track_ids = ["track_003", "track-001", "track-002"]
    for track_id in track_ids:
        _add(client, bearer_headers, track_id)

    response = client.get(URL, headers=bearer_headers)
    assert response.status_code == 200
    data = response.json()
    assert (data["total"], data["limit"], data["offset"]) == (3, 20, 0)
    assert {item["id"] for item in data["items"]} == set(track_ids)
    for item in data["items"]:
        card = client.get(f"/api/v1/tracks/{item['id']}")
        assert card.status_code == 200
        assert item == card.json()

    deleted = client.delete(f"{URL}/track-001", headers=bearer_headers)
    assert deleted.status_code == 204
    assert deleted.content == b""

    remaining = client.get(URL, headers=bearer_headers)
    assert remaining.status_code == 200
    remaining_data = remaining.json()
    assert remaining_data["total"] == 2
    assert {item["id"] for item in remaining_data["items"]} == {"track-002", "track_003"}
    # Удаление из избранного не удаляет сам трек из каталога.
    assert client.get("/api/v1/tracks/track-001").status_code == 200

    # Повторное удаление идемпотентно.
    repeated = client.delete(f"{URL}/track-001", headers=bearer_headers)
    assert repeated.status_code == 204
    assert repeated.content == b""
    assert client.get(URL, headers=bearer_headers).json()["total"] == 2


def test_repeated_put_does_not_create_duplicate(
    client, catalog, db_engine, bearer_headers, registered_user,
):
    _add(client, bearer_headers, "track-001")
    first = client.get(URL, headers=bearer_headers).json()
    with Session(db_engine) as db:
        created_at = db.get(
            Favorite, (UUID(registered_user["id"]), "track-001")
        ).created_at

    _add(client, bearer_headers, "track-001")
    second = client.get(URL, headers=bearer_headers).json()

    assert second["total"] == 1
    assert second["items"] == first["items"]
    with Session(db_engine) as db:
        favorites = db.query(Favorite).all()
        assert len(favorites) == 1
        assert favorites[0].created_at == created_at


def test_concurrent_put_is_reported_as_success(
    client, catalog, bearer_headers, monkeypatch,
):
    _add(client, bearer_headers, "track-001")
    real_get = Session.get
    favorite_reads = 0

    def get(self, entity, ident, **kwargs):
        # Первое чтение избранного «не видит» запись, как при параллельном PUT:
        # вставка упадёт на первичном ключе, но ответ должен остаться 204.
        nonlocal favorite_reads
        if entity is Favorite:
            favorite_reads += 1
            if favorite_reads == 1:
                return None
        return real_get(self, entity, ident, **kwargs)

    monkeypatch.setattr(Session, "get", get)

    response = client.put(f"{URL}/track-001", headers=bearer_headers)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(URL, headers=bearer_headers).json()["total"] == 1


def test_favorites_without_valid_token(client, catalog):
    assert_unauthorized(client.get(URL))
    assert_unauthorized(client.put(f"{URL}/track-001"))
    assert_unauthorized(client.delete(f"{URL}/track-001"))
    assert_unauthorized(client.get(URL, headers={"Authorization": "Bearer invalid"}))


def test_favorites_require_bearer_and_ignore_login_cookie(client, registered_user, catalog):
    login = client.post("/api/v1/auth/login", json=CREDENTIALS)
    assert login.status_code == 200

    # Как и /users/me, избранное принимает только Bearer-токен, но не cookie.
    assert_unauthorized(client.get(URL))
    assert_unauthorized(client.put(f"{URL}/track-001"))


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_unknown_track_returns_404(client, catalog, bearer_headers, method):
    response = client.request(method, f"{URL}/missing-track", headers=bearer_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRACK_NOT_FOUND"
    assert client.get(URL, headers=bearer_headers).json()["total"] == 0


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize("track_id", ["bad id!", "трек", "a" * 129])
def test_invalid_track_id_returns_400(client, catalog, bearer_headers, method, track_id):
    response = client.request(method, f"{URL}/{track_id}", headers=bearer_headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"limit": "abc"}, {"offset": -1}, {"offset": "abc"}],
)
def test_invalid_pagination_returns_400(client, bearer_headers, params):
    response = client.get(URL, params=params, headers=bearer_headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_pagination(client, catalog, bearer_headers):
    track_ids = ["track-001", "track-002", "track_003"]
    for track_id in track_ids:
        _add(client, bearer_headers, track_id)
    full = client.get(URL, headers=bearer_headers).json()
    items = full["items"]
    assert len(items) == 3

    for offset in (0, 1, 2, 3, 10**30):
        response = client.get(
            URL, params={"limit": 1, "offset": offset}, headers=bearer_headers
        )
        assert response.status_code == 200
        assert response.json() == {
            "items": items[offset:offset + 1],
            "total": 3,
            "limit": 1,
            "offset": offset,
        }


def test_newest_favorites_come_first(client, catalog, db_engine, bearer_headers):
    for track_id in ["track-001", "track-002", "track_003"]:
        _add(client, bearer_headers, track_id)

    now = datetime.now(UTC)
    with Session(db_engine) as db:
        timestamps = {
            "track-001": now - timedelta(minutes=2),
            "track-002": now,
            "track_003": now - timedelta(minutes=1),
        }
        for track_id, created_at in timestamps.items():
            db.query(Favorite).filter(Favorite.track_id == track_id).update(
                {"created_at": created_at}
            )
        db.commit()

    response = client.get(URL, headers=bearer_headers)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [
        "track-002",
        "track_003",
        "track-001",
    ]


def test_equal_timestamps_are_ordered_by_track_id(client, catalog, db_engine, bearer_headers):
    for track_id in ["track-002", "track-001"]:
        _add(client, bearer_headers, track_id)

    with Session(db_engine) as db:
        db.query(Favorite).update({"created_at": datetime.now(UTC)})
        db.commit()

    response = client.get(URL, headers=bearer_headers)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == ["track-001", "track-002"]


def test_users_see_only_their_own_favorites(client, catalog, bearer_headers):
    other_headers = _other_user_headers(client)

    _add(client, bearer_headers, "track-001")
    _add(client, other_headers, "track-002")

    mine = client.get(URL, headers=bearer_headers)
    assert mine.status_code == 200
    assert mine.json()["total"] == 1
    assert [item["id"] for item in mine.json()["items"]] == ["track-001"]

    theirs = client.get(URL, headers=other_headers)
    assert theirs.status_code == 200
    assert theirs.json()["total"] == 1
    assert [item["id"] for item in theirs.json()["items"]] == ["track-002"]


def test_one_track_can_be_favorite_of_several_users(client, catalog, bearer_headers):
    other_headers = _other_user_headers(client)

    _add(client, bearer_headers, "track-001")
    _add(client, other_headers, "track-001")

    assert client.get(URL, headers=bearer_headers).json()["total"] == 1
    assert client.get(URL, headers=other_headers).json()["total"] == 1

    # Удаление у одного пользователя не затрагивает избранное другого.
    deleted = client.delete(f"{URL}/track-001", headers=bearer_headers)
    assert deleted.status_code == 204
    assert client.get(URL, headers=bearer_headers).json()["total"] == 0
    assert client.get(URL, headers=other_headers).json()["total"] == 1


def test_foreign_favorite_is_not_affected_by_delete(client, catalog, bearer_headers):
    other_headers = _other_user_headers(client)
    _add(client, bearer_headers, "track-001")

    # У второго пользователя этого трека в избранном нет: DELETE идемпотентен.
    response = client.delete(f"{URL}/track-001", headers=other_headers)

    assert response.status_code == 204
    assert client.get(URL, headers=other_headers).json()["total"] == 0
    assert client.get(URL, headers=bearer_headers).json()["total"] == 1


def test_favorites_openapi_contract(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]

    collection = paths[URL]
    assert {"200", "400", "401", "500"} <= set(collection["get"]["responses"])
    assert "422" not in collection["get"]["responses"]
    assert collection["get"]["security"] == [{"HTTPBearer": []}]

    item_url = f"{URL}/{{track_id}}"
    for method in ("put", "delete"):
        operation = paths[item_url][method]
        assert {"204", "400", "401", "404"} <= set(operation["responses"])
        assert "422" not in operation["responses"]
        assert operation["security"] == [{"HTTPBearer": []}]
