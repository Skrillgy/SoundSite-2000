from typing import Annotated

from fastapi import APIRouter, Path as PathParam, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.core.errors import ApiError
from app.models.favorite import Favorite
from app.models.track import Track
from app.schemas.favorite import FavoriteListResponse
from app.schemas.track import TrackResponse

router = APIRouter(prefix="/users/me/favorites", tags=["favorites"])
TrackId = Annotated[str, PathParam(pattern=r"^[A-Za-z0-9_-]{1,128}$")]

_READ_ERRORS = {
    400: {"description": "Некорректные параметры запроса"},
    401: {"description": "Требуется действующий Bearer-токен"},
    500: {"description": "Внутренняя ошибка сервера"},
}
_WRITE_ERRORS = {
    400: {"description": "Некорректный идентификатор трека"},
    401: {"description": "Требуется действующий Bearer-токен"},
    404: {"description": "Трек не найден (TRACK_NOT_FOUND)"},
}


@router.get("", response_model=FavoriteListResponse, responses=_READ_ERRORS)
def list_favorites(
    db: DbSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> FavoriteListResponse:
    favorite_filter = Favorite.user_id == current_user.id
    total = db.scalar(
        select(func.count()).select_from(Favorite).where(favorite_filter)
    )
    items = []
    if offset < total:
        # Сначала недавно добавленные. track_id разрешает ничьи при одинаковом
        # created_at, чтобы страницы пагинации не пересекались.
        tracks = db.scalars(
            select(Track)
            .join(Favorite, Favorite.track_id == Track.id)
            .where(favorite_filter)
            .order_by(Favorite.created_at.desc(), Favorite.track_id)
            .limit(limit)
            .offset(offset)
        ).all()
        items = [TrackResponse.model_validate(track) for track in tracks]
    return FavoriteListResponse(items=items, total=total, limit=limit, offset=offset)


@router.put("/{track_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_WRITE_ERRORS)
def add_favorite(db: DbSession, current_user: CurrentUser, track_id: TrackId) -> Response:
    if db.get(Track, track_id) is None:
        raise ApiError(404, "TRACK_NOT_FOUND", "Трек не найден")

    # Повторный PUT не создаёт дубль и не меняет дату добавления.
    if db.get(Favorite, (current_user.id, track_id)) is None:
        db.add(Favorite(user_id=current_user.id, track_id=track_id))
        try:
            db.commit()
        except IntegrityError:
            # Параллельный PUT успел раньше: избранное уже есть, это не ошибка.
            db.rollback()
            if db.get(Favorite, (current_user.id, track_id)) is None:
                raise
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{track_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_WRITE_ERRORS)
def remove_favorite(db: DbSession, current_user: CurrentUser, track_id: TrackId) -> Response:
    if db.get(Track, track_id) is None:
        raise ApiError(404, "TRACK_NOT_FOUND", "Трек не найден")

    # Удаление идемпотентно: если трека нет в избранном, ответ всё равно 204.
    favorite = db.get(Favorite, (current_user.id, track_id))
    if favorite is not None:
        db.delete(favorite)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
