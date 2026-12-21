import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE
from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token
from app.models.refresh_session import RefreshSession
from tests.conftest import CREDENTIALS


LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/users/me"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def refresh_headers(token):
    return {"Cookie": f"{REFRESH_TOKEN_COOKIE}={token}"}


def assert_unauthorized(response):
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def login(client):
    response = client.post(LOGIN_URL, json=CREDENTIALS)

    assert response.status_code == 200

    access_token = response.json()["access_token"]
    refresh_token = response.cookies.get(REFRESH_TOKEN_COOKIE)

    assert refresh_token

    client.cookies.clear()

    return access_token, refresh_token


def test_login_creates_refresh_session(
    client, registered_user, db_engine
):
    response = client.post(LOGIN_URL, json=CREDENTIALS)

    assert response.status_code == 200

    refresh_token = response.cookies.get(REFRESH_TOKEN_COOKIE)

    assert refresh_token
    assert response.cookies.get(ACCESS_TOKEN_COOKIE)

    cookies = response.headers.get_list("set-cookie")

    refresh_cookie = next(
        cookie for cookie in cookies
        if cookie.startswith(f"{REFRESH_TOKEN_COOKIE}=")
    ).lower()

    assert "httponly" in refresh_cookie
    assert "secure" in refresh_cookie
    assert "samesite=lax" in refresh_cookie
    assert "path=/api/v1/auth" in refresh_cookie

    with Session(db_engine) as db:
        session = db.scalar(select(RefreshSession))

        assert session is not None
        assert session.user_id == UUID(registered_user["id"])
        assert session.token_hash == hashlib.sha256(
            refresh_token.encode()
        ).hexdigest()

        assert session.token_hash != refresh_token
        assert session.expires_at - session.created_at == timedelta(days=7)


def test_refresh_rotates_token(
    client, registered_user, db_engine
):
    _, old_refresh = login(client)

    with Session(db_engine) as db:
        expires_before = db.scalar(
            select(RefreshSession.expires_at)
        )

    response = client.post(
        REFRESH_URL,
        headers=refresh_headers(old_refresh),
    )

    assert response.status_code == 200

    data = response.json()
    new_refresh = response.cookies.get(REFRESH_TOKEN_COOKIE)

    assert new_refresh
    assert new_refresh != old_refresh
    assert data["token_type"] == "Bearer"
    assert 0 < data["expires_in"] <= 3600

    assert response.cookies.get(ACCESS_TOKEN_COOKIE) == (
        data["access_token"]
    )

    assert decode_access_token(data["access_token"]) == (
        UUID(registered_user["id"])
    )

    with Session(db_engine) as db:
        expires_after = db.scalar(
            select(RefreshSession.expires_at)
        )

    assert expires_after == expires_before

    client.cookies.clear()

    assert_unauthorized(
        client.post(
            REFRESH_URL,
            headers=refresh_headers(old_refresh),
        )
    )

    profile = client.get(
        ME_URL,
        headers=bearer(data["access_token"]),
    )

    assert profile.status_code == 200
    assert profile.json() == registered_user

    response = client.post(
        REFRESH_URL,
        headers=refresh_headers(new_refresh),
    )

    assert response.status_code == 200


def test_refresh_without_cookie_returns_401(client):
    assert_unauthorized(client.post(REFRESH_URL))


def test_refresh_does_not_accept_bearer_only(
    client, registered_user
):
    access_token, _ = login(client)

    assert_unauthorized(
        client.post(
            REFRESH_URL,
            headers=bearer(access_token),
        )
    )


def test_refresh_does_not_accept_audio_cookie(
    client, registered_user
):
    access_token, _ = login(client)

    assert_unauthorized(
        client.post(
            REFRESH_URL,
            headers={
                "Cookie": f"{ACCESS_TOKEN_COOKIE}={access_token}"
            },
        )
    )


def test_refresh_rejects_invalid_token(client):
    assert_unauthorized(
        client.post(
            REFRESH_URL,
            headers=refresh_headers("invalid-token"),
        )
    )


def test_refresh_works_after_access_token_expired(
    client, registered_user
):
    _, refresh_token = login(client)

    expired_access = create_access_token(
        UUID(registered_user["id"]),
        ttl_seconds=-60,
    )

    response = client.post(
        REFRESH_URL,
        headers={
            **bearer(expired_access),
            **refresh_headers(refresh_token),
        },
    )

    assert response.status_code == 200
    assert decode_access_token(
        response.json()["access_token"]
    ) == UUID(registered_user["id"])


def test_refresh_rejects_expired_session(
    client, registered_user, db_engine
):
    _, refresh_token = login(client)

    with Session(db_engine) as db:
        db.execute(
            update(RefreshSession).values(
                expires_at=datetime.now(UTC) - timedelta(seconds=1)
            )
        )
        db.commit()

    assert_unauthorized(
        client.post(
            REFRESH_URL,
            headers=refresh_headers(refresh_token),
        )
    )


def test_refresh_limits_access_token_to_remaining_session(
    client, registered_user, db_engine
):
    _, refresh_token = login(client)

    expires_at = datetime.now(UTC) + timedelta(seconds=40)

    with Session(db_engine) as db:
        db.execute(
            update(RefreshSession).values(
                expires_at=expires_at
            )
        )
        db.commit()

    response = client.post(
        REFRESH_URL,
        headers=refresh_headers(refresh_token),
    )

    assert response.status_code == 200

    data = response.json()

    assert 0 < data["expires_in"] <= 40

    claims = jwt.decode(
        data["access_token"],
        get_settings().jwt_secret,
        algorithms=["HS256"],
    )

    assert claims["exp"] <= int(expires_at.timestamp())


def test_logout_revokes_refresh_session(
    client, registered_user, db_engine
):
    _, refresh_token = login(client)

    response = client.post(
        LOGOUT_URL,
        headers=refresh_headers(refresh_token),
    )

    assert response.status_code == 204

    cookies = response.headers.get_list("set-cookie")

    for name in (ACCESS_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE):
        cookie = next(
            c for c in cookies if c.startswith(f"{name}=")
        )

        assert "max-age=0" in cookie.lower()

    with Session(db_engine) as db:
        assert db.scalar(select(RefreshSession)) is None

    assert_unauthorized(
        client.post(
            REFRESH_URL,
            headers=refresh_headers(refresh_token),
        )
    )


def test_refresh_openapi_contract(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()
    operation = schema["paths"][REFRESH_URL]["post"]

    assert operation["security"] == [{"RefreshCookie": []}]

    assert set(operation["responses"]) == {
        "200", "401", "500"
    }

    security = schema["components"]["securitySchemes"][
        "RefreshCookie"
    ]

    assert security["in"] == "cookie"
    assert security["name"] == REFRESH_TOKEN_COOKIE