from uuid import UUID

import pytest

from app.core.security import create_access_token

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