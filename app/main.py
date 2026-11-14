from fastapi import FastAPI

from app.api import auth, health, users, tracks
from app.core.config import get_settings
from app.core.errors import register_error_handlers

get_settings()  # fail at startup, not on the first request, if the configuration is invalid

app = FastAPI(title="SoundSite-2000")
register_error_handlers(app)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(tracks.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")