import json
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from app.api.deps import ACCESS_TOKEN_COOKIE
from app.core.config import get_settings
from app.core.security import create_access_token
from app.import_tracks import import_tracks
from tests.conftest import CREDENTIALS

ORIGIN = "https://testserver"
TRACKS = f"{ORIGIN}/api/v1/tracks"
AUDIO_URL = f"{TRACKS}/track-001/audio"
AUDIO_BYTES = b"\x00\xff\x12\x80" * 20_000
SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"


@pytest.fixture
def audio_file(db_engine, tmp_path, monkeypatch):
    root = tmp_path / "audio"
    root.mkdir()
    path = root / "track-001.mp3"
    path.write_bytes(AUDIO_BYTES)
    monkeypatch.setattr(get_settings(), "audio_root", root)
    with Session(db_engine) as db:
        import_tracks(db, json.loads(SAMPLE.read_text(encoding="utf-8")))
    return path


@pytest.fixture
def access_token(client, registered_user):
    response = client.post(f"{ORIGIN}/api/v1/auth/login", json=CREDENTIALS)
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert client.cookies[ACCESS_TOKEN_COOKIE] == token
    return token


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def assert_full_audio(response):
    assert response.status_code == 200
    assert response.content == AUDIO_BYTES
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["content-length"] == str(len(AUDIO_BYTES))
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["accept-ranges"] == "bytes"


def assert_head_audio(response):
    assert response.status_code == 200
    assert response.content == b""
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["content-length"] == str(len(AUDIO_BYTES))
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["accept-ranges"] == "bytes"


def assert_unauthorized(response):
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_get_audio_with_bearer(client, audio_file, access_token):
    client.cookies.clear()
    assert_full_audio(client.get(AUDIO_URL, headers=bearer(access_token)))


def test_get_audio_with_cookie_from_login(client, audio_file, access_token):
    assert_full_audio(client.get(AUDIO_URL))


def test_get_audio_range_returns_exact_requested_bytes(client, audio_file, access_token):
    start, end = 7, 18
    response = client.get(AUDIO_URL, headers={"Range": f"bytes={start}-{end}"})

    assert response.status_code == 206
    assert response.content == AUDIO_BYTES[start:end + 1]
    assert response.headers["content-range"] == f"bytes {start}-{end}/{len(AUDIO_BYTES)}"
    assert response.headers["content-length"] == str(end - start + 1)
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["cache-control"] == "private, no-store"


def test_get_audio_range_outside_file_returns_416(client, audio_file, access_token):
    response = client.get(AUDIO_URL, headers={"Range": f"bytes={len(AUDIO_BYTES)}-"})

    assert response.status_code == 416
    assert response.headers["content-range"] == f"bytes */{len(AUDIO_BYTES)}"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["cache-control"] == "private, no-store"

@pytest.mark.parametrize(
        "range_template",
        ["bytes={digits}-", "bytes=0-{digits}", "bytes=-{digits}"],
        ids=["start", "end", "suffix"]
)
def test_get_audio_range_with_very_long_number_returns_416(client, audio_file, access_token, range_template):
    range_header = range_template.format(digits="9" * 5000)
    response = client.get(AUDIO_URL, headers={"Range": range_header})

    assert response.status_code == 416
    assert response.headers["content-range"] == f"bytes */{len(AUDIO_BYTES)}"

@pytest.mark.parametrize("track_id", ["track-001", "unknown-track"])
def test_get_audio_without_credentials(client, audio_file, track_id):
    assert_unauthorized(client.get(f"{TRACKS}/{track_id}/audio"))


@pytest.mark.parametrize("authorization", ["Bearer invalid-token", "Basic dGVzdA==", ""])
def test_invalid_authorization_takes_priority_over_valid_cookie(
    client, audio_file, access_token, authorization,
):
    response = client.get(AUDIO_URL, headers={"Authorization": authorization})
    assert_unauthorized(response)


@pytest.mark.parametrize("use_cookie", [False, True])
def test_expired_audio_credentials(client, audio_file, registered_user, use_cookie):
    token = create_access_token(UUID(registered_user["id"]), ttl_seconds=-1)
    headers = {"Cookie": f"{ACCESS_TOKEN_COOKIE}={token}"} if use_cookie else bearer(token)
    assert_unauthorized(client.get(AUDIO_URL, headers=headers))


def test_profile_still_requires_bearer(client, access_token):
    assert_unauthorized(client.get(f"{ORIGIN}/api/v1/users/me"))


def test_unknown_audio_track(client, audio_file, access_token):
    response = client.get(f"{TRACKS}/unknown-track/audio")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRACK_NOT_FOUND"


def test_catalog_record_with_missing_audio_file(client, audio_file, access_token):
    audio_file.unlink()
    response = client.get(AUDIO_URL)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"


def test_head_audio_with_bearer(client, audio_file, access_token):
    client.cookies.clear()
    assert_head_audio(client.head(AUDIO_URL, headers=bearer(access_token)))


def test_head_audio_with_cookie_from_login(client, audio_file, access_token):
    assert_head_audio(client.head(AUDIO_URL))


def test_head_audio_headers_match_get(client, audio_file, access_token):
    head_response = client.head(AUDIO_URL)
    get_response = client.get(AUDIO_URL)
    assert head_response.status_code == get_response.status_code == 200
    assert head_response.headers == get_response.headers


def test_head_audio_ignores_range_header(client, audio_file, access_token):
    assert_head_audio(client.head(AUDIO_URL, headers={"Range": "bytes=0-3"}))


# Ответы HEAD не содержат тела, поэтому для ошибок проверяется только статус.
@pytest.mark.parametrize("track_id", ["track-001", "unknown-track"])
def test_head_audio_without_credentials(client, audio_file, track_id):
    assert client.head(f"{TRACKS}/{track_id}/audio").status_code == 401


@pytest.mark.parametrize("authorization", ["Bearer invalid-token", "Basic dGVzdA==", ""])
def test_head_invalid_authorization_takes_priority_over_valid_cookie(
    client, audio_file, access_token, authorization,
):
    response = client.head(AUDIO_URL, headers={"Authorization": authorization})
    assert response.status_code == 401


@pytest.mark.parametrize("use_cookie", [False, True])
def test_head_expired_audio_credentials(client, audio_file, registered_user, use_cookie):
    token = create_access_token(UUID(registered_user["id"]), ttl_seconds=-1)
    headers = {"Cookie": f"{ACCESS_TOKEN_COOKIE}={token}"} if use_cookie else bearer(token)
    assert client.head(AUDIO_URL, headers=headers).status_code == 401


def test_head_unknown_audio_track(client, audio_file, access_token):
    assert client.head(f"{TRACKS}/unknown-track/audio").status_code == 404


def test_head_audio_with_missing_audio_file(client, audio_file, access_token):
    audio_file.unlink()
    assert client.head(AUDIO_URL).status_code == 500
