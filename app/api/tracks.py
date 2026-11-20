from collections.abc import Iterator
from pathlib import Path
from stat import S_ISREG
from typing import Annotated

from fastapi import APIRouter, Depends, Path as PathParam, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select

from app.api.deps import DbSession, get_audio_user
from app.core.config import get_settings
from app.core.errors import ApiError
from app.models.track import Track
from app.schemas.track import TrackListResponse, TrackResponse, CatalogErrorResponse

router = APIRouter(prefix="/tracks", tags=["tracks"])
TrackId = Annotated[str, PathParam(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


@router.get(
        "",
        response_model=TrackListResponse,
        responses={
            400: {"model": CatalogErrorResponse, "description": "Некорректные параметры запроса"},
            500: {"model": CatalogErrorResponse, "description": "Внутренняя ошибка сервера"}
        }
)
def list_tracks(
    db: DbSession,
    q: str | None = None,
    genre: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TrackListResponse:
    filters = []
    if q:
        filters.append(or_(
            Track.title.icontains(q, autoescape=True),
            Track.artist.icontains(q, autoescape=True),
        ))
    if genre is not None:
        filters.append(Track.genre == genre)
    total = db.scalar(select(func.count()).select_from(Track).where(*filters))
    tracks = []
    if offset < total:
        tracks = db.scalars(
            select(Track).where(*filters).order_by(Track.id).limit(limit).offset(offset)
        ).all()
    return TrackListResponse(
        items=[TrackResponse.model_validate(track) for track in tracks],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
        "/{track_id}",
        response_model=TrackResponse,
        responses={
            400: {"model": CatalogErrorResponse, "description": "Некорректные параметры запроса"},
            404: {"model": CatalogErrorResponse, "description": "Трек не найден (TRACK_NOT_FOUND)"},
            500: {"model": CatalogErrorResponse, "description": "Внутренняя ошибка сервера"}
        }
)
def get_track(
    db: DbSession,
    track_id: TrackId
) -> Track:
    track = db.get(Track, track_id)
    if track is None:
        raise ApiError(404, "TRACK_NOT_FOUND", "Трек не найден")
    return track


def _iter_audio(path: Path) -> Iterator[bytes]:
    with path.open("rb") as audio_file:
        while chunk := audio_file.read(64 * 1024):
            yield chunk


@router.get(
    "/{track_id}/audio",
    dependencies=[Depends(get_audio_user)],
    response_class=StreamingResponse,
    responses={
        200: {"content": {"audio/mpeg": {"schema": {"type": "string", "format": "binary"}}}},
        400: {"model": CatalogErrorResponse, "description": "Некорректный идентификатор трека"},
        401: {"model": CatalogErrorResponse, "description": "Требуется авторизация"},
        404: {"model": CatalogErrorResponse, "description": "Трек не найден (TRACK_NOT_FOUND)"},
        500: {"model": CatalogErrorResponse, "description": "Внутренняя ошибка сервера"}
    }
)
def get_track_audio(db: DbSession, track_id: TrackId) -> StreamingResponse:
    track = get_track(db, track_id)
    try:
        root = get_settings().audio_root.resolve()
        relative_path = Path(track.audio_file).relative_to("audio")
        path = (root / relative_path).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Audio path is outside the audio root")
        file_stat = path.stat()
        if not S_ISREG(file_stat.st_mode):
            raise ValueError("Audio path is not a regular file")
    except (OSError, RuntimeError, ValueError) as exc:
        raise ApiError(500, "INTERNAL_ERROR", "Внутренняя ошибка сервера") from exc

    return StreamingResponse(
        _iter_audio(path),
        media_type="audio/mpeg",
        headers={
            "Content-Length": str(file_stat.st_size),
            "Cache-Control": "private, no-store"
        }
    )