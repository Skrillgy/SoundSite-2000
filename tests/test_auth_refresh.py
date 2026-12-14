from uuid import UUID

from app.api.deps import ACCESS_TOKEN_COOKIE
from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token
from tests.conftest import CREDENTIALS

LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
ME_URL = "/api/v1/users/me"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def assert_unauthorized(response) -> None:
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["www-authenticate"] == "Bearer"


def login(client):
    response = client.post(LOGIN_URL, json=CREDENTIALS)
    assert response.status_code == 200
    client.cookies.clear()
    return response.json()["access_token"]


def test_refresh_returns_valid_token_and_renews_audio_cookie(client, registered_user):
    old_token = login(client)

    response = client.post(REFRESH_URL, headers=bearer(old_token))

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == get_settings().access_token_ttl_seconds
    assert decode_access_token(body["access_token"]) == UUID(registered_user["id"])
    assert client.cookies.get(ACCESS_TOKEN_COOKIE) == body["access_token"]

    client.cookies.clear()
    profile = client.get(ME_URL, headers=bearer(body["access_token"]))
    assert profile.status_code == 200
    assert profile.json() == registered_user


def test_refresh_without_token_returns_401(client):
    assert_unauthorized(client.post(REFRESH_URL))


def test_refresh_does_not_accept_audio_cookie_instead_of_bearer(client, registered_user):
    token = client.post(LOGIN_URL, json=CREDENTIALS).json()["access_token"]
    assert client.cookies.get(ACCESS_TOKEN_COOKIE) == token

    assert_unauthorized(client.post(REFRESH_URL))


def test_refresh_with_expired_token_returns_401(client, registered_user):
    token = create_access_token(UUID(registered_user["id"]), ttl_seconds=-1)

    assert_unauthorized(client.post(REFRESH_URL, headers=bearer(token)))
