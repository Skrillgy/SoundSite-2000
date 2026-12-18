from pydantic import BaseModel


class SoundBlindTrackResponse(BaseModel):
    track_id: str
    audio_url: str
    duration_ms: int