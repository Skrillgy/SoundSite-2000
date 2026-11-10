from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import DbSession
from app.models.track import Track
from app.schemas.track import TrackListResponse, TrackResponse

router = APIRouter(prefix='/tracks', tags=['tracks'])

@router.get('', response_model=TrackListResponse)
def list_tracks(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0
) -> TrackListResponse:
    total = db.execute(select(func.count()).select_from(Track)).scalar_one()
    items: list[TrackResponse] = []

    if offset < total:
        statement = select(Track).order_by(Track.id).limit(limit).offset(offset)
        items = [TrackResponse.model_validate(track) for track in db.scalars(statement)]

    return TrackListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset
    )