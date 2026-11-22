from uuid import uuid4

import jwt

from app.core.config import get_settings
from app.core.security import ALGORITHM, create_access_token
from tests.conftest import CREDENTIALS

LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/users/me"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def login(client):
    response = client.post(LOGIN_URL, json=CREDENTIALS)
    assert response.status_code == 200
    client.cookies.clear()
    return response


def assert_unauthorized(response, code="UNAUTHORIZED"):
    assert response.status_code == 401
    assert response.json()["error"]["code"] == code
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_returns_token(client, registered_user):
    body = login(client).json()

    assert body["access_token"]
    assert body["token_type"] == "Bearer"
    assert body["expires_in"] == get_settings().access_token_ttl_seconds


def test_login_sets_protected_cookie(client, registered_user):
    response = login(client)

    cookie = response.headers["set-cookie"]
    assert cookie.startswith("SoundSite2000_audio=")
    cookie = cookie.lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert f"max-age={get_settings().access_token_ttl_seconds}" in cookie


def test_wrong_password_returns_401(client, registered_user):
    response = client.post(LOGIN_URL, json={**CREDENTIALS, "password": "wrong-password"})

    assert_unauthorized(response, code="INVALID_CREDENTIALS")
    assert "set-cookie" not in response.headers


def test_unknown_email_gets_same_response_as_wrong_password(client, registered_user):
    wrong_password = client.post(LOGIN_URL, json={**CREDENTIALS, "password": "wrong-password"})
    unknown_email = client.post(LOGIN_URL, json={**CREDENTIALS, "email": "nobody@example.com"})

    assert_unauthorized(unknown_email, code="INVALID_CREDENTIALS")
    assert "set-cookie" not in unknown_email.headers
    assert unknown_email.status_code == wrong_password.status_code
    assert unknown_email.json() == wrong_password.json()


def test_profile_with_valid_token(client, registered_user):
    token = login(client).json()["access_token"]

    response = client.get(ME_URL, headers=bearer(token))

    assert response.status_code == 200
    assert response.json() == registered_user


def test_profile_with_cookie(client, registered_user):
    token = login(client).json()["access_token"]

    response = client.get(ME_URL, headers={"Cookie": f"SoundSite2000_audio={token}"})

    assert response.status_code == 401
    assert_unauthorized(response)


def test_profile_without_token_returns_401(client):
    assert_unauthorized(client.get(ME_URL))


def test_profile_with_garbage_token_returns_401(client):
    assert_unauthorized(client.get(ME_URL, headers=bearer("garbage")))


def test_profile_with_expired_token_returns_401(client, registered_user):
    token = create_access_token(registered_user["id"], ttl_seconds=-1)

    assert_unauthorized(client.get(ME_URL, headers=bearer(token)))


def test_profile_with_token_signed_by_other_key_returns_401(client, registered_user):
    valid = login(client).json()["access_token"]
    claims = jwt.decode(valid, options={"verify_signature": False})
    forged = jwt.encode(claims, "another-secret-of-a-sufficient-length!", algorithm=ALGORITHM)

    assert_unauthorized(client.get(ME_URL, headers=bearer(forged)))


def test_profile_of_nonexistent_user_returns_401(client):
    token = create_access_token(uuid4())

    assert_unauthorized(client.get(ME_URL, headers=bearer(token)))


def test_invalid_header_is_not_replaced_by_valid_cookie(client, registered_user):
    token = login(client).json()["access_token"]

    response = client.get(
        ME_URL, headers={**bearer("garbage"), "Cookie": f"SoundSite2000_audio={token}"}
    )

    assert_unauthorized(response)


def test_logout_deletes_protected_cookie(client, registered_user):
    login_response = client.post(LOGIN_URL, json=CREDENTIALS)
    assert login_response.status_code == 200
    assert "SoundSite2000_audio" in login_response.headers["set-cookie"]

    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert "soundsite2000_audio=" in cookie
    assert "max-age=0" in cookie
    assert "path=/" in cookie
