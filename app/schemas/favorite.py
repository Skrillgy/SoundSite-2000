from pydantic import BaseModel

from app.schemas.track import TrackResponse


class FavoriteListResponse(BaseModel):
    items: list[TrackResponse]
    total: int
    limit: int
    offset: int
