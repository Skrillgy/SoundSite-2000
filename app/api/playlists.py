from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.errors import ApiError
from app.models.playlist import Playlist, PlaylistTrack
from app.models.user import User
from app.schemas.playlist import (
    CreatePlaylistRequest, PlaylistListResponse, PlaylistResponse, UpdatePlaylistRequest,
)

router = APIRouter(prefix="/playlists", tags=["playlists"])


def _visible_playlist(db: DbSession, playlist_id: UUID, user: User | None) -> Playlist:
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or (
        not playlist.is_public and (user is None or playlist.owner_id != user.id)
    ):
        raise ApiError(404, "PLAYLIST_NOT_FOUND", "Плейлист не найден")
    return playlist


def get_readable_playlist(db: DbSession, playlist_id: UUID, user: OptionalUser) -> Playlist:
    return _visible_playlist(db, playlist_id, user)


def get_owned_playlist(db: DbSession, playlist_id: UUID, user: CurrentUser) -> Playlist:
    playlist = _visible_playlist(db, playlist_id, user)
    if playlist.owner_id != user.id:
        raise ApiError(403, "FORBIDDEN", "Изменять плейлист может только его владелец")
    return playlist


ReadablePlaylist = Annotated[Playlist, Depends(get_readable_playlist)]
OwnedPlaylist = Annotated[Playlist, Depends(get_owned_playlist)]


def _playlist_response(playlist: Playlist, track_count: int) -> PlaylistResponse:
    return PlaylistResponse(
        id=playlist.id,
        owner_id=playlist.owner_id,
        name=playlist.name,
        is_public=playlist.is_public,
        created_at=playlist.created_at,
        updated_at=playlist.updated_at,
        track_count=track_count,
    )


def _playlist_detail(db: DbSession, playlist: Playlist) -> PlaylistResponse:
    count = db.scalar(
        select(func.count()).select_from(PlaylistTrack)
        .where(PlaylistTrack.playlist_id == playlist.id)
    )
    return _playlist_response(playlist, count)

@router.post(
    "",
    response_model=PlaylistResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Некорректные данные запроса"},
        401: {"description": "Требуется действующий Bearer-токен"}
    }
)
def create_playlist(
    payload: CreatePlaylistRequest,
    db: DbSession,
    current_user: CurrentUser
) -> PlaylistResponse:
    playlist = Playlist(
        owner_id=current_user.id,
        name=payload.name,
        is_public=payload.is_public
    )
    db.add(playlist)
    db.commit()
    db.refresh(playlist)

    return _playlist_response(playlist, 0)

@router.get(
    "",
    response_model=PlaylistListResponse,
    responses={
        400: {"description": "Некорректные параметры запроса"},
        401: {"description": "Требуется действующий Bearer-токен"},
        500: {"description": "Внутренняя ошибка сервера"}
    }
)
def list_playlists(
    db: DbSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0
) -> PlaylistListResponse:
    owner_filter = Playlist.owner_id == current_user.id
    total = db.scalar(select(func.count()).select_from(Playlist).where(owner_filter))
    items = []

    if offset < total:
        track_count = (
            select(func.count())
            .select_from(PlaylistTrack)
            .where(PlaylistTrack.playlist_id == Playlist.id)
            .scalar_subquery()
        )
        page = (
            select(Playlist, track_count)
            .where(owner_filter)
            .order_by(Playlist.created_at.desc(), Playlist.id)
            .limit(limit)
            .offset(offset)
        )
        items = [
            _playlist_response(playlist, count)
            for playlist, count in db.execute(page)
        ]

    return PlaylistListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{playlist_id}", responses={
    400: {"description": "Некорректный идентификатор плейлиста"},
    401: {"description": "Недействительный Bearer-токен"},
    404: {"description": "Плейлист не найден"},
}, openapi_extra={"security": [{}]})
def get_playlist(db: DbSession, playlist: ReadablePlaylist) -> PlaylistResponse:
    return _playlist_detail(db, playlist)


_WRITE_ERRORS = {
    400: {"description": "Некорректные данные запроса"},
    401: {"description": "Требуется действующий Bearer-токен"},
    403: {"description": "Изменять плейлист может только владелец"},
    404: {"description": "Плейлист не найден"},
}


@router.patch("/{playlist_id}", responses=_WRITE_ERRORS)
def update_playlist(
    payload: UpdatePlaylistRequest, db: DbSession, playlist: OwnedPlaylist,
) -> PlaylistResponse:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(playlist, field, value)
    if db.is_modified(playlist):
        playlist.updated_at = datetime.now(UTC)
        db.commit()
    return _playlist_detail(db, playlist)


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_WRITE_ERRORS)
def delete_playlist(db: DbSession, playlist: OwnedPlaylist) -> Response:
    db.delete(playlist)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
