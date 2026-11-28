from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StrictBool, StringConstraints, field_serializer, field_validator

PlaylistName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

class CreatePlaylistRequest (BaseModel):
    name: PlaylistName
    is_public: StrictBool


class UpdatePlaylistRequest(BaseModel):
    name: PlaylistName | None = None
    is_public: StrictBool | None = None

    @field_validator("name", "is_public")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Значение не может быть null")
        return value

class PlaylistResponse(BaseModel):
    id: UUID
    owner_id: UUID
    name: str
    is_public: bool
    created_at: datetime
    updated_at: datetime
    track_count: int

    @field_serializer("created_at", "updated_at")
    def serialize_timestamp(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).isoformat().removesuffix("+00:00") + "Z"

class PlaylistListResponse(BaseModel):
    items: list[PlaylistResponse]
    total: int
    limit: int
    offset: int
