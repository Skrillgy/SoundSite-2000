import re
from collections.abc import Iterator
from os import stat_result
from pathlib import Path
from stat import S_ISREG
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path as PathParam, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select, case

from app.api.deps import DbSession, get_audio_user
from app.core.config import get_settings
from app.core.errors import ApiError
from app.models.listening import Playback
from app.models.track import Track
from app.schemas.track import (
    CatalogErrorResponse, PopularTrackItem, PopularTracksResponse,
    SimilarTrackItem, SimilarTracksResponse, TrackListResponse, TrackResponse,
)

router = APIRouter(prefix="/tracks", tags=["tracks"])
recommendations_router = APIRouter(prefix="/recommendations", tags=["recommendations"])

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


@recommendations_router.get(
    "/popular",
    response_model=PopularTracksResponse,
    responses={
        400: {"model": CatalogErrorResponse, "description": "Некорректные параметры запроса"},
        500: {"model": CatalogErrorResponse, "description": "Внутренняя ошибка сервера"},
    },
)
def get_popular_tracks(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PopularTracksResponse:
    completed = (
        select(Playback.track_id, func.count().label("completed_count"))
        .where(Playback.is_completed.is_(True))
        .group_by(Playback.track_id)
        .subquery()
    )
    total = db.scalar(select(func.count()).select_from(completed))
    items = []
    if offset < total:
        track_order = Track.id
        if db.get_bind().dialect.name == "postgresql":
            track_order = Track.id.collate("C")
        rows = db.execute(
            select(Track, completed.c.completed_count)
            .join(completed, completed.c.track_id == Track.id)
            .order_by(completed.c.completed_count.desc(), track_order.asc())
            .limit(limit)
            .offset(offset)
        )
        items = [
            PopularTrackItem(track=TrackResponse.model_validate(track), score=count)
            for track, count in rows
        ]
    return PopularTracksResponse(items=items, total=total, limit=limit, offset=offset)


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

@router.get(
         "/{track_id}/similar",
         response_model=SimilarTracksResponse,
         responses={
             400: {
                 "model": CatalogErrorResponse,
                 "description": "Некорректные параметры запроса"
             },
             404: {
                 "model": CatalogErrorResponse,
                 "description": "Трек не найден (TRACK_NOT_FOUND)"
             },
             500: {
                 "model": CatalogErrorResponse,
                 "description": "Внутренняя ошибка сервера"
             }
         }
)
def get_similar_tracks(
    db: DbSession,
    track_id: TrackId,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0
) -> SimilarTracksResponse:
    source = get_track(db, track_id)

    score = (
        case(((Track.artist == source.artist) & (Track.artist != ""), 3), else_=0)
        + case(((Track.genre == source.genre) & (Track.genre != ""), 2), else_=0)
        + case(((Track.album == source.album) & (Track.album != ""), 1), else_=0)
    )
    filters = (Track.id != source.id, score > 0)

    total = db.scalar(select(func.count()).select_from(Track).where(*filters))
    items = []

    if offset <total:
        track_order = Track.id
        if db.get_bind().dialect.name == "postgresql":
            track_order = Track.id.collate("C")

        rows = db.execute(
            select(Track, score.label("score"))
            .where(*filters)
            .order_by(score.desc(), track_order.asc())
            .limit(limit)
            .offset(offset)
        )
        items = [
            SimilarTrackItem(track=TrackResponse.model_validate(track), score=points)
            for track, points in rows
        ]

    return SimilarTracksResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset
    )

def _resolve_audio_file(db: DbSession, track_id: str) -> tuple[Path, stat_result]:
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
    return path, file_stat


def _iter_audio(path: Path, start: int = 0, length: int | None = None) -> Iterator[bytes]:
    with path.open("rb") as audio_file:
        audio_file.seek(start)
        remaining = length
        while remaining is None or remaining > 0:
            chunk = audio_file.read(64 * 1024 if remaining is None else min(64 * 1024, remaining))
            if not chunk:
                break
            yield chunk
            if remaining is not None:
                remaining -= len(chunk)


def _parse_range(value: str, file_size: int) -> tuple[int, int] | None:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", value.strip())
    if match is None or not any(match.groups()) or file_size == 0:
        return None

    start_text, end_text = match.groups()
    try:
        start = int(start_text) if start_text else None
        end = int(end_text) if end_text else None
    except ValueError:
        return None

    if start is not None:
        if start >= file_size:
            return None
        end = min(end, file_size - 1) if end is not None else file_size - 1
        if end < start:
            return None
        return start, end

    if end is None or end == 0:
        return None
    return max(file_size - end, 0), file_size - 1

@router.get(
    "/{track_id}/audio",
    dependencies=[Depends(get_audio_user)],
    response_class=StreamingResponse,
    responses={
        200: {"content": {"audio/mpeg": {"schema": {"type": "string", "format": "binary"}}}},
        206: {"content": {"audio/mpeg": {"schema": {"type": "string", "format": "binary"}}}},
        400: {"model": CatalogErrorResponse, "description": "Некорректный идентификатор трека"},
        401: {"model": CatalogErrorResponse, "description": "Требуется авторизация"},
        404: {"model": CatalogErrorResponse, "description": "Трек не найден (TRACK_NOT_FOUND)"},
        416: {"model": CatalogErrorResponse, "description": "Запрошенный диапазон недоступен"},
        500: {"model": CatalogErrorResponse, "description": "Внутренняя ошибка сервера"}
    }
)
def get_track_audio(
    db: DbSession,
    track_id: TrackId,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> StreamingResponse:
    path, file_stat = _resolve_audio_file(db, track_id)

    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
    }
    start = 0
    end = file_stat.st_size - 1
    status_code = 200
    if range_header is not None:
        byte_range = _parse_range(range_header, file_stat.st_size)
        if byte_range is None:
            raise ApiError(
                416,
                "RANGE_NOT_SATISFIABLE",
                "Запрошенный диапазон недоступен",
                {**headers, "Content-Range": f"bytes */{file_stat.st_size}"},
            )
        start, end = byte_range
        status_code = 206
        headers["Content-Range"] = f"bytes {start}-{end}/{file_stat.st_size}"

    content_length = max(end - start + 1, 0)
    headers["Content-Length"] = str(content_length)
    return StreamingResponse(
        _iter_audio(path, start, content_length),
        status_code=status_code,
        media_type="audio/mpeg",
        headers=headers,
    )


@router.head(
    "/{track_id}/audio",
    dependencies=[Depends(get_audio_user)],
    response_class=Response,
    responses={
        200: {"description": "Заголовки аудиофайла без тела ответа"},
        400: {"model": CatalogErrorResponse, "description": "Некорректный идентификатор трека"},
        401: {"model": CatalogErrorResponse, "description": "Требуется авторизация"},
        404: {"model": CatalogErrorResponse, "description": "Трек не найден (TRACK_NOT_FOUND)"},
        500: {"model": CatalogErrorResponse, "description": "Внутренняя ошибка сервера"}
    }
)
def head_track_audio(
    db: DbSession,
    track_id: TrackId,
) -> Response:
    # Range для HEAD не обрабатывается: всегда 200 с длиной целого файла.
    _, file_stat = _resolve_audio_file(db, track_id)
    return Response(
        status_code=200,
        media_type="audio/mpeg",
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "private, no-store",
            "Content-Length": str(file_stat.st_size),
        },
    )
