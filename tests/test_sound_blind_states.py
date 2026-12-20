import json
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token
from app.import_tracks import import_tracks

NEXT = "/api/v1/sound-blind/next"


def test_invalid_and_expired_tokens(client, registered_user):
    expired = create_access_token(UUID(registered_user["id"]), ttl_seconds=-60)
    for token in ("invalid", expired):
        response = client.get(NEXT, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_empty_catalog_and_restart(client, registered_user, db_engine, tmp_path, monkeypatch):
    token = create_access_token(UUID(registered_user["id"]))
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(get_settings(), "audio_root", tmp_path)

    empty = client.get(NEXT, headers=headers)
    assert empty.status_code == 404
    assert empty.json()["error"]["code"] == "SOUND_BLIND_NO_TRACKS"

    sample = Path(__file__).parent / "data" / "tracks_sample.json"
    track = json.loads(sample.read_text(encoding="utf-8"))[0]
    with Session(db_engine) as db:
        import_tracks(db, [track])
    audio = tmp_path / Path(track["audio_file"]).name
    audio.write_bytes(b"test audio")

    first = client.get(NEXT, headers=headers)
    assert first.status_code == 200
    assert set(first.json()) == {"track_id", "audio_url", "duration_ms"}
    assert first.json()["track_id"] == track["id"]

    excluded = client.get(NEXT, headers=headers, params={"exclude_track_id": track["id"]})
    assert excluded.status_code == 404
    assert excluded.json()["error"]["code"] == "SOUND_BLIND_NO_TRACKS"
    assert client.get(NEXT, headers=headers).json() == first.json()

    url = first.json()["audio_url"]
    assert client.get(url, headers=headers).content == audio.read_bytes()
    audio.unlink()
    assert client.get(url, headers=headers).status_code == 500
    assert client.get(NEXT, headers=headers).status_code == 404
