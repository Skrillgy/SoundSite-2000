from fastapi import FastAPI

from app.api import auth, favorites, health, history, listening, playlists, sound_blind, tracks, users
from app.core.config import get_settings
from app.core.errors import register_error_handlers

get_settings()

app = FastAPI(title="SoundSite-2000")
register_error_handlers(app)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(sound_blind.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(tracks.router, prefix="/api/v1")
app.include_router(tracks.recommendations_router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
app.include_router(playlists.router, prefix="/api/v1")
app.include_router(favorites.router, prefix="/api/v1")
app.include_router(history.router, prefix="/api/v1")
app.include_router(listening.router, prefix="/api/v1")

default_openapi = app.openapi


def catalog_openapi():
    schema = default_openapi()
    for path in ("/api/v1/tracks", "/api/v1/recommendations/popular", "/api/v1/tracks/{track_id}", "/api/v1/tracks/{track_id}/audio", "/api/v1/tracks/{track_id}/similar"):
        schema["paths"][path]["get"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/tracks/{track_id}/audio"]["head"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/playlists"]["post"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/playlists"]["get"]["responses"].pop("422", None)
    for method in ("get", "patch", "delete"):
        schema["paths"]["/api/v1/playlists/{playlist_id}"][method]["responses"].pop("422", None)
    for method in ("get", "post"):
        schema["paths"]["/api/v1/playlists/{playlist_id}/tracks"][method]["responses"].pop("422", None)
    schema["paths"]["/api/v1/playlists/{playlist_id}/tracks/{track_id}"]["delete"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/playlists/{playlist_id}/tracks/order"]["put"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/users/me/favorites"]["get"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/users/me/history"]["get"]["responses"].pop("422", None)
    for method in ("put", "delete"):
        schema["paths"]["/api/v1/users/me/favorites/{track_id}"][method]["responses"].pop("422", None)
    schema["paths"]["/api/v1/listening-events"]["post"]["responses"].pop("422", None)
    schema["paths"]["/api/v1/sound-blind/next"]["get"]["responses"].pop("422", None)
    return schema

app.openapi = catalog_openapi
