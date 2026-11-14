from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.api.deps import DbSession
from app.models.track import Track
from app.schemas.track import TrackListResponse, TrackResponse, CatalogErrorResponse

router = APIRouter(prefix="/tracks", tags=["tracks"])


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
