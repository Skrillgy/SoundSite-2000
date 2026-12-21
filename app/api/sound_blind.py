import random
from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.api.tracks import _resolve_audio_file
from app.core.errors import ApiError
from app.models.track import Track
from app.schemas.sound_blind import SoundBlindTrackResponse
from app.schemas.track import CatalogErrorResponse


router = APIRouter(prefix="/sound-blind", tags=["sound-blind"])


@router.get(
    "/next",
    response_model=SoundBlindTrackResponse,
    summary="Получить случайный трек Sound Blind",
    description=(
        "Возвращает случайный доступный трек без метаданных. "
        "Позволяет исключить предыдущую композицию. "
        "Не создаёт событий прослушивания."
    ),
    responses={
        200: {
            "description": "Доступный трек найден",
            "headers": {
                "Cache-Control": {
                    "schema": {"type": "string"},
                    "description": "private, no-store"
                }
            }
        },
        400: {
            "model": CatalogErrorResponse,
            "description": "Некорректный exclude_track_id (VALIDATION_ERROR)"
        },
        401: {
            "model": CatalogErrorResponse,
            "description": "Требуется авторизация (UNAUTHORIZED)"
        },
        404: {
            "model": CatalogErrorResponse,
            "description": "Нет доступных треков (SOUND_BLIND_NO_TRACKS)"
        },
        500: {
            "model": CatalogErrorResponse,
            "description": "Внутренняя ошибка сервера (INTERNAL_ERROR)"
        }
    }
)
def get_next_sound_blind_track(
    db: DbSession,
    _: CurrentUser,
    response: Response,
    exclude_track_id: Annotated[
        str | None,
        Query(
            pattern=r"^[A-Za-z0-9_-]{1,128}$",
            description="ID предыдущего трека, который необходимо исключить"
        ),
    ] = None,
) -> SoundBlindTrackResponse:
    response.headers["Cache-Control"] = "private, no-store"

    statement = select(Track).where(Track.duration_ms > 0)

    if exclude_track_id is not None:
        statement = statement.where(Track.id != exclude_track_id)

    tracks = db.scalars(statement).all()

    available_tracks = []

    for track in tracks:
        try:
            _resolve_audio_file(db, track.id)
        except ApiError:
            continue

        available_tracks.append(track)

    if not available_tracks:
        raise ApiError(
            404,
            "SOUND_BLIND_NO_TRACKS",
            "Нет доступных треков для Sound Blind",
        )

    track = random.choice(available_tracks)

    return SoundBlindTrackResponse(
        track_id=track.id,
        audio_url=f"/api/v1/tracks/{track.id}/audio",
        duration_ms=track.duration_ms,
    )