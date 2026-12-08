from fastapi import APIRouter, Response, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.api.tracks import get_track
from app.core.errors import ApiError
from app.models.listening import ListeningEvent, Playback
from app.models.user import User
from app.schemas.listening import ListeningEventResponse, ListeningStartRequest

router = APIRouter(prefix="/listening-events", tags=["listening-events"])


def _is_replay(db: DbSession, payload: ListeningStartRequest, user: User) -> bool:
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
    elif db.get(Playback, payload.playback_id) is None:
        return False

    raise ApiError(409, "LISTENING_EVENT_CONFLICT", "Конфликт идентификаторов события")


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": ListeningEventResponse, "description": "Событие уже принято"},
        400: {"description": "Некорректные данные события"},
        401: {"description": "Требуется действующий Bearer-токен"},
        404: {"description": "Трек не найден"},
        409: {"description": "Конфликт идентификаторов события"},
    },
)
def accept_listening_start(
    payload: ListeningStartRequest, db: DbSession, user: CurrentUser, response: Response,
) -> ListeningEventResponse:
    result = ListeningEventResponse(
        event_id=payload.event_id, playback_id=payload.playback_id, accepted=True,
    )
    if _is_replay(db, payload, user):
        response.status_code = status.HTTP_200_OK
        return result

    get_track(db, payload.track_id)
    try:
        db.add(Playback(id=payload.playback_id, user_id=user.id, track_id=payload.track_id))
        db.flush()
        db.add(ListeningEvent(**payload.model_dump(exclude={"track_id"})))
        db.commit()
    except IntegrityError:
        db.rollback()
        # A concurrent request may have committed the same identifiers.
        if not _is_replay(db, payload, user):
            raise
        response.status_code = status.HTTP_200_OK
    return result
