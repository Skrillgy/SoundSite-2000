from fastapi import FastAPI

from app.api import auth
from app.core.errors import register_error_handlers

app = FastAPI(title="SoundSite-2000")
register_error_handlers(app)
app.include_router(auth.router, prefix="/api/v1")
