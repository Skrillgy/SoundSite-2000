from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.listening import ListeningEvent, Playback
from tests.test_sound_blind import (
    URL,
    access_token,
    bearer,
    sound_blind_catalog
)


def test_sound_blind_openapi_contract(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200

    schema = response.json()
    operation = schema["paths"][URL]["get"]

    assert set(operation["responses"]) == {
        "200", "400", "401", "404", "500"
    }

    assert operation["security"] == [{"HTTPBearer": []}]

    parameters = operation["parameters"]
    parameter = next(
        p for p in parameters
        if p["name"] == "exclude_track_id"
    )

    assert parameter["in"] == "query"
    assert parameter["required"] is False

    response_schema = schema["components"]["schemas"][
        "SoundBlindTrackResponse"
    ]

    assert set(response_schema["properties"]) == {
        "track_id", "audio_url", "duration_ms"
    }

    assert "Cache-Control" in operation["responses"]["200"]["headers"]

    for status in ("400", "401", "404", "500"):
        error_schema = operation["responses"][status]["content"][
            "application/json"
        ]["schema"]

        assert error_schema["$ref"] == (
            "#/components/schemas/CatalogErrorResponse"
        )


def test_sound_blind_accepts_unknown_exclude_id(
    client, sound_blind_catalog, access_token
):
    response = client.get(
        URL,
        params={"exclude_track_id": "unknown-track"},
        headers=bearer(access_token)
    )

    assert response.status_code == 200

    data = response.json()

    assert set(data) == {
        "track_id", "audio_url", "duration_ms"
    }

    assert data["track_id"] != "unknown-track"
    assert data["duration_ms"] > 0


def test_sound_blind_skips_unavailable_tracks(
    client, sound_blind_catalog, access_token
):
    (sound_blind_catalog / "track-001.mp3").unlink()
    (sound_blind_catalog / "track-002.mp3").unlink()

    response = client.get(
        URL,
        headers=bearer(access_token)
    )

    assert response.status_code == 200
    assert response.json()["track_id"] == "track_003"


def test_sound_blind_does_not_create_playback_or_events(
    client, sound_blind_catalog, access_token, db_engine
):
    def counts():
        with Session(db_engine) as db:
            return (
                db.scalar(select(func.count()).select_from(Playback)),
                db.scalar(select(func.count()).select_from(ListeningEvent))
            )

    before = counts()

    for _ in range(3):
        response = client.get(
            URL,
            headers=bearer(access_token)
        )

        assert response.status_code == 200

    assert counts() == before