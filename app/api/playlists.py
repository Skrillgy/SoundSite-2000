from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.models.playlist import Playlist, PlaylistTrack
from app.schemas.playlist import CreatePlaylistRequest, PlaylistListResponse, PlaylistResponse

router = APIRouter(prefix="/playlists", tags=["playlists"])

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

    return PlaylistResponse(
        id=playlist.id,
        owner_id=playlist.owner_id,
        name=playlist.name,
        is_public=playlist.is_public,
        created_at=playlist.created_at,
        updated_at=playlist.updated_at,
        track_count=0
    )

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
            PlaylistResponse(
                id=playlist.id,
                owner_id=playlist.owner_id,
                name=playlist.name,
                is_public=playlist.is_public,
                created_at=playlist.created_at,
                updated_at=playlist.updated_at,
                track_count=count
            )
            for playlist, count in db.execute(page)
        ]

    return PlaylistListResponse(items=items, total=total, limit=limit, offset=offset)