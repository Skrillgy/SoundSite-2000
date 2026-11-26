from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.models.playlist import Playlist
from app.schemas.playlist import CreatePlaylistRequest, PlaylistResponse

router = APIRouter(prefix="/playlists", tags=["playlists"])

@router.post(
    "",
    response_model=PlaylistResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Некорректные данные запроса"},
        401: {"description": "Требуется действующий Bearer-токен"}
    },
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