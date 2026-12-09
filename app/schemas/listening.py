from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

StartCounter = Annotated[int, Field(strict=True, ge=0, le=0)]


class ListeningEventFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    playback_id: UUID
    track_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


class ListeningStartRequest(ListeningEventFields):
    type: Literal["start"]
    sequence: Annotated[int, Field(strict=True, ge=0, le=2**31 - 1)]
    position_ms: StartCounter
    listened_ms: StartCounter


class ListeningContinuationRequest(ListeningEventFields):
    type: Literal["progress", "completed", "stop"]
    sequence: Annotated[int, Field(strict=True, ge=0, le=2**31 - 1)]
    position_ms: Annotated[int, Field(strict=True, ge=0, le=2**31 - 1)]
    listened_ms: Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]


ListeningEventRequest = Annotated[
    ListeningStartRequest | ListeningContinuationRequest, Field(discriminator="type"),
]


class ListeningEventResponse(BaseModel):
    event_id: UUID
    playback_id: UUID
    accepted: bool
