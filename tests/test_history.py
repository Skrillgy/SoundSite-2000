import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.import_tracks import import_tracks
from app.models.listening import ListeningEvent, Playback
from app.schemas.history import HistoryItem

URL = "/api/v1/users/me/history"
START = datetime(2026, 12, 1, 12, tzinfo=UTC)


@pytest.fixture
def bearer_headers(registered_user):
    token = create_access_token(UUID(registered_user["id"]))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def history_data(client, registered_user, db_engine):
    other = client.post(
        "/api/v1/auth/register",
        json={"email": "other-history@example.com", "password": "correct-password"},
    )
    assert other.status_code == 201
    owner_id = UUID(registered_user["id"])
    other_id = UUID(other.json()["id"])
    sample = Path(__file__).parent / "data" / "tracks_sample.json"
    with Session(db_engine) as db:
        import_tracks(db, json.loads(sample.read_text(encoding="utf-8")))
        for number, state, hour in [
            (4, "start", 0), (3, "progress", 1),
            (2, "completed", 2), (1, "stop", 2),
        ]:
            started = START + timedelta(hours=hour)
            completed = state == "completed"
            db.add(Playback(
                id=UUID(int=number), user_id=owner_id,
                track_id="track-002" if number == 1 else "track-001",
                started_at=started,
                last_event_at=START + timedelta(days=1) if number == 4 else started,
                last_sequence=0 if state == "start" else 1,
                position_ms=0 if state == "start" else 30000,
                listened_ms=160000 if completed else (0 if state == "start" else 30000),
                is_completed=completed, is_closed=state in ("completed", "stop"),
                completed_at=started if completed else None,
                last_event_type=state,
            ))
        db.add(Playback(
            id=UUID(int=5), user_id=other_id, track_id="track-001",
            started_at=START + timedelta(days=2),
        ))
        db.flush()
        db.add_all([
            ListeningEvent(
                event_id=UUID(int=100), playback_id=UUID(int=3),
                sequence=0, type="start", position_ms=0, listened_ms=0,
            ),
            ListeningEvent(
                event_id=UUID(int=101), playback_id=UUID(int=3),
                sequence=1, type="progress", position_ms=30000, listened_ms=30000,
            ),
        ])
        db.commit()
    return other_id


def test_history_empty(client, bearer_headers):
    response = client.get(URL, headers=bearer_headers)
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_history_own_playbacks_order_and_contract(client, bearer_headers, history_data):
    response = client.get(URL, headers=bearer_headers)
    assert response.status_code == 200
    data = response.json()
    assert (data["total"], data["limit"], data["offset"]) == (4, 20, 0)
    assert [item["playback_id"] for item in data["items"]] == [
        str(UUID(int=n)) for n in (1, 2, 3, 4)
    ]
    for item, state, hour in zip(
        data["items"], ("stop", "completed", "progress", "start"), (2, 2, 1, 0),
    ):
        card = client.get(f"/api/v1/tracks/{item['track']['id']}")
        assert card.status_code == 200
        timestamp = (START + timedelta(hours=hour)).isoformat().replace("+00:00", "Z")
        assert item == {
            "playback_id": item["playback_id"], "track": card.json(),
            "started_at": timestamp,
            "last_event_at": "2026-12-02T12:00:00Z" if state == "start" else timestamp,
            "position_ms": 0 if state == "start" else 30000,
            "listened_ms": 160000 if state == "completed" else (0 if state == "start" else 30000),
            "is_completed": state == "completed",
            "completed_at": timestamp if state == "completed" else None,
            "is_closed": state in ("completed", "stop"), "last_event_type": state,
        }


def test_history_cannot_select_another_user(client, bearer_headers, history_data):
    response = client.get(URL, params={"user_id": str(history_data)}, headers=bearer_headers)
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert str(UUID(int=5)) not in [item["playback_id"] for item in response.json()["items"]]
    token = create_access_token(history_data)
    other = client.get(URL, headers={"Authorization": f"Bearer {token}"})
    assert other.status_code == 200
    assert other.json()["total"] == 1
    assert other.json()["items"][0]["playback_id"] == str(UUID(int=5))


@pytest.mark.parametrize("limit,offset", [(1, 0), (1, 1), (2, 2), (100, 0), (20, 4), (20, 10**30)])
def test_history_pagination(client, bearer_headers, history_data, limit, offset):
    full = client.get(URL, headers=bearer_headers).json()["items"]
    response = client.get(URL, params={"limit": limit, "offset": offset}, headers=bearer_headers)
    assert response.status_code == 200
    assert response.json() == {
        "items": full[offset:offset + limit], "total": 4, "limit": limit, "offset": offset,
    }


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"limit": "abc"}, {"offset": -1}, {"offset": "abc"},
])
def test_history_invalid_pagination(client, bearer_headers, params):
    response = client.get(URL, params=params, headers=bearer_headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("auth", ["missing", "invalid", "expired", "unknown-user", "cookie"])
def test_history_requires_bearer(client, registered_user, auth):
    user_id = UUID(registered_user["id"])
    token = create_access_token(user_id)
    headers = {}
    if auth == "invalid":
        headers["Authorization"] = "Bearer invalid"
    elif auth == "expired":
        headers["Authorization"] = f"Bearer {create_access_token(user_id, ttl_seconds=-1)}"
    elif auth == "unknown-user":
        headers["Authorization"] = f"Bearer {create_access_token(UUID(int=999))}"
    elif auth == "cookie":
        headers["Cookie"] = f"SoundSite2000_audio={token}"
    response = client.get(URL, headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_history_serializes_timezone(client, bearer_headers, history_data):
    item = client.get(URL, headers=bearer_headers).json()["items"][1]
    local_time = datetime(2026, 12, 1, 18, tzinfo=timezone(timedelta(hours=4)))
    item.update(started_at=local_time, last_event_at=local_time, completed_at=local_time)
    result = HistoryItem.model_validate(item).model_dump(mode="json")
    for field in ("started_at", "last_event_at", "completed_at"):
        assert result[field] == "2026-12-01T14:00:00Z"


def test_history_openapi(client):
    operation = client.get("/openapi.json").json()["paths"][URL]["get"]
    assert set(operation["responses"]) == {"200", "400", "401", "500"}
    assert operation["security"] == [{"HTTPBearer": []}]
