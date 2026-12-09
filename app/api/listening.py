from datetime import UTC, datetime

from fastapi import APIRouter, Response, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.api.tracks import get_track
from app.core.errors import ApiError
from app.models.listening import ListeningEvent, Playback
from app.models.user import User
from app.schemas.listening import (
    ListeningContinuationRequest, ListeningEventRequest, ListeningEventResponse,
)

router = APIRouter(prefix="/listening-events", tags=["listening-events"])


def _is_replay(db: DbSession, payload: ListeningEventRequest, user: User) -> bool:
    event = db.get(ListeningEvent, payload.event_id)
    if event is not None:
        playback = db.get(Playback, event.playback_id)
        if (
            playback is not None
            and playback.user_id == user.id
            and playback.track_id == payload.track_id
            and event.playback_id == payload.playback_id
            and event.type == payload.type
            and event.sequence == payload.sequence
            and event.position_ms == payload.position_ms
            and event.listened_ms == payload.listened_ms
        ):
            return True
    else:
        return False

    raise _identifier_conflict()


def _identifier_conflict() -> ApiError:
    return ApiError(409, "EVENT_ID_CONFLICT", "Конфликт идентификатора события")


def _advance_playback(
    playback: Playback, payload: ListeningContinuationRequest, duration_ms: int, now: datetime,
) -> None:
    if playback.track_id != payload.track_id:
        raise ApiError(409, "PLAYBACK_TRACK_MISMATCH", "Трек не соответствует воспроизведению")
    if playback.is_closed:
        raise ApiError(409, "PLAYBACK_CLOSED", "Воспроизведение уже закрыто")
    if payload.sequence != playback.last_sequence + 1:
        raise ApiError(409, "INVALID_EVENT_SEQUENCE", "Нарушена последовательность событий")
    if payload.position_ms > duration_ms:
        raise ApiError(400, "VALIDATION_ERROR", "Некорректная позиция")
    if payload.listened_ms < playback.listened_ms:
        raise ApiError(409, "LISTENED_TIME_DECREASED", "Время прослушивания уменьшилось")

    threshold_reached = 5 * payload.listened_ms >= 4 * duration_ms

    if payload.type == "completed" and not threshold_reached:
        raise ApiError(400, "COMPLETION_THRESHOLD_NOT_REACHED", "Порог дослушивания не достигнут")
    if payload.type == "stop" and threshold_reached:
        raise ApiError(400, "VALIDATION_ERROR", "Необходимо отправить событие completed")

    playback.last_sequence = payload.sequence
    playback.position_ms = payload.position_ms
    playback.listened_ms = payload.listened_ms
    playback.last_event_type = payload.type
    playback.last_event_at = now
    playback.is_closed = payload.type in ("completed", "stop")
    playback.is_completed = payload.type == "completed"
    playback.completed_at = now if playback.is_completed else None


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": ListeningEventResponse, "description": "Событие уже принято"},
        400: {"description": "Некорректные данные события"},
        401: {"description": "Требуется действующий Bearer-токен"},
        404: {"description": "Трек не найден"},
        409: {"description": "Конфликт идентификаторов или состояния воспроизведения"},
    },
)
def accept_listening_event(
    payload: ListeningEventRequest, db: DbSession, user: CurrentUser, response: Response,
) -> ListeningEventResponse:
    result = ListeningEventResponse(
        event_id=payload.event_id, playback_id=payload.playback_id, accepted=True,
    )
    # Serialize state transitions for the same playback in PostgreSQL.
    playback = db.get(Playback, payload.playback_id, with_for_update=True)
    if _is_replay(db, payload, user):
        response.status_code = status.HTTP_200_OK
        return result

    now = datetime.now(UTC)
    try:
        if payload.type == "start":
            if payload.sequence != 0:
                raise ApiError(409, "INVALID_EVENT_SEQUENCE", "Начальное событие должно иметь sequence = 0")
            if playback is not None:
                raise ApiError(409, "PLAYBACK_ALREADY_EXISTS", "Воспроизведение уже существует")
            get_track(db, payload.track_id)
            db.add(Playback(
                id=payload.playback_id, user_id=user.id, track_id=payload.track_id,
                started_at=now, last_event_at=now,
            ))
            db.flush()
        else:
            if playback is None or playback.user_id != user.id:
                raise ApiError(409, "PLAYBACK_NOT_STARTED", "Воспроизведение не начато")
            track = get_track(db, playback.track_id)
            _advance_playback(playback, payload, track.duration_ms, now)
        db.add(ListeningEvent(**payload.model_dump(exclude={"track_id"}), created_at=now))
        db.commit()
    except IntegrityError:
        db.rollback()
        # A concurrent request may have committed the same identifiers.
        if not _is_replay(db, payload, user):
            if payload.type == "start" and db.get(Playback, payload.playback_id) is not None:
                raise ApiError(
                    409, "PLAYBACK_ALREADY_EXISTS", "Воспроизведение уже существует"
                )
            raise
        response.status_code = status.HTTP_200_OK
    return result
