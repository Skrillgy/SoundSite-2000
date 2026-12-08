from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.models.listening import Playback
from app.models.track import Track
from app.schemas.history import HistoryItem, HistoryResponse
from app.schemas.track import TrackResponse

router = APIRouter(prefix="/users/me/history", tags=["history"])


@router.get("", response_model=HistoryResponse, responses={
    400: {"description": "Некорректные параметры запроса"},
    401: {"description": "Требуется действующий Bearer-токен"},
    500: {"description": "Внутренняя ошибка сервера"},
})
def list_history(
    db: DbSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> HistoryResponse:
    user_filter = Playback.user_id == current_user.id
    total = db.scalar(select(func.count()).select_from(Playback).where(user_filter))
    items = []
    if offset < total:
        rows = db.execute(
            select(Playback, Track)
            .join(Track, Track.id == Playback.track_id)
            .where(user_filter)
            .order_by(Playback.started_at.desc(), Playback.id)
            .limit(limit)
            .offset(offset)
        )
        items = [
            HistoryItem(
                playback_id=playback.id,
                track=TrackResponse.model_validate(track),
                started_at=playback.started_at,
                last_event_at=playback.last_event_at,
                position_ms=playback.position_ms,
                listened_ms=playback.listened_ms,
                is_completed=playback.is_completed,
                completed_at=playback.completed_at,
                is_closed=playback.is_closed,
                last_event_type=playback.last_event_type,
            )
            for playback, track in rows
        ]
    return HistoryResponse(items=items, total=total, limit=limit, offset=offset)
