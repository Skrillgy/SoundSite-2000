from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, field_serializer

from app.schemas.track import TrackResponse


class HistoryItem(BaseModel):
    playback_id: UUID
    track: TrackResponse
    started_at: datetime
    last_event_at: datetime
    position_ms: int
    listened_ms: int
    is_completed: bool
    completed_at: datetime | None
    is_closed: bool
    last_event_type: Literal["start", "progress", "completed", "stop"]

    @field_serializer("started_at", "last_event_at", "completed_at")
    def serialize_timestamp(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).isoformat().removesuffix("+00:00") + "Z"


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
    total: int
    limit: int
    offset: int
