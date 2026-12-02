from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy import func, select, update

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.errors import ApiError
from app.models.playlist import Playlist, PlaylistTrack
from app.models.track import Track
from app.models.user import User
from app.schemas.playlist import (
    AddPlaylistTrackRequest,
    CreatePlaylistRequest,
    PlaylistListResponse,
    PlaylistResponse,
    PlaylistTrackResponse,
    PlaylistTracksResponse,
    UpdatePlaylistRequest,
    ReorderPlaylistTracksRequest,
)
from app.schemas.track import TrackResponse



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

@router.get(
        "/{playlist_id}/tracks",
        responses={
            400: {"description": "Некорректные параметры запроса"},
            401: {"description": "Недействительный Bearer-токен"},
            404: {"description": "Плейлист не найден"},
            500: {"description": "Внутренняя ошибка сервера"}
        },
        openapi_extra={"security": [{}]},
)
def list_playlist_tracks(
    db: DbSession,
    playlist: ReadablePlaylist,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PlaylistTracksResponse:
    playlist_filter = PlaylistTrack.playlist_id == playlist.id
    total = db.scalar(
        select(func.count()).select_from(PlaylistTrack).where(playlist_filter)
    )
    items = []
    if offset < total:
        rows = db.execute(
            select(PlaylistTrack.position, Track)
            .join(Track, Track.id == PlaylistTrack.track_id)
            .where(playlist_filter)
            .order_by(PlaylistTrack.position, PlaylistTrack.track_id)
            .limit(limit)
            .offset(offset)
        )
        items = [
            PlaylistTrackResponse(
                position=position,
                track=TrackResponse.model_validate(track),
            )
            for position, track in rows
        ]
    return PlaylistTracksResponse(
        items=items, total=total, limit=limit, offset=offset,
    )


@router.post(
    "/{playlist_id}/tracks",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        **_WRITE_ERRORS,
        409: {"description": "Трек уже есть в плейлисте"},
    },
)
def add_playlist_track(
    payload: AddPlaylistTrackRequest,
    db: DbSession,
    playlist: OwnedPlaylist,
) -> Response:
    db.execute(
        select(Playlist.id)
        .where(Playlist.id == playlist.id)
        .with_for_update()
    ).scalar_one()

    if db.get(Track, payload.track_id) is None:
        raise ApiError(404, "TRACK_NOT_FOUND", "Трек не найден")

    if db.get(PlaylistTrack, (playlist.id, payload.track_id)) is not None:
        raise ApiError(
            409, "TRACK_ALREADY_IN_PLAYLIST", "Трек уже есть в плейлисте",
        )

    last_position = db.scalar(
        select(func.max(PlaylistTrack.position))
        .where(PlaylistTrack.playlist_id == playlist.id)
    )
    position = 0 if last_position is None else last_position + 1
    db.add(PlaylistTrack(
        playlist_id=playlist.id,
        track_id=payload.track_id,
        position=position,
    ))
    playlist.updated_at = datetime.now(UTC)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{playlist_id}/tracks/{track_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_WRITE_ERRORS,
)
def delete_playlist_track(
    db: DbSession,
    playlist: OwnedPlaylist,
    track_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,128}$")],
) -> Response:
    db.execute(
        select(Playlist.id)
        .where(Playlist.id == playlist.id)
        .with_for_update()
    ).scalar_one()

    if db.get(Track, track_id) is None:
        raise ApiError(404, "TRACK_NOT_FOUND", "Трек не найден")

    entry = db.get(PlaylistTrack, (playlist.id, track_id))
    if entry is not None:
        position = entry.position
        db.delete(entry)
        db.flush()
        db.execute(
            update(PlaylistTrack)
            .where(
                PlaylistTrack.playlist_id == playlist.id,
                PlaylistTrack.position > position,
            )
            .values(position=PlaylistTrack.position - 1)
        )
        playlist.updated_at = datetime.now(UTC)
        db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/{playlist_id}/tracks/order",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_WRITE_ERRORS,
)
def reorder_playlist_tracks(
    payload: ReorderPlaylistTracksRequest,
    db: DbSession,
    playlist: OwnedPlaylist,
) -> Response:
    db.execute(
        select(Playlist.id)
        .where(Playlist.id == playlist.id)
        .with_for_update()
    ).scalar_one()

    entries = db.scalars(
        select(PlaylistTrack)
        .where(PlaylistTrack.playlist_id == playlist.id)
    ).all()
    tracks = {entry.track_id: entry for entry in entries}
    requested_ids = payload.track_ids

    if (
        len(requested_ids) != len(set(requested_ids))
        or set(requested_ids) != set(tracks)
    ):
        raise ApiError(
            400, "INVALID_PLAYLIST_ORDER",
            "Укажите все треки плейлиста ровно по одному разу",
        )

    for position, track_id in enumerate(requested_ids):
        tracks[track_id].position = position

    playlist.updated_at = datetime.now(UTC)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
