from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

StartCounter = Annotated[int, Field(strict=True, ge=0, le=0)]


class ListeningStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    playback_id: UUID
    track_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]
    type: Literal["start"]
    sequence: StartCounter
    position_ms: StartCounter
    listened_ms: StartCounter


class ListeningEventResponse(BaseModel):
    event_id: UUID
    playback_id: UUID
    accepted: bool
