from pydantic import BaseModel, ConfigDict, computed_field


class TrackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    artist: str
    album: str | None
    genre: str
    duration_ms: int
    cover_url: str | None
    license: str
    license_url: str
    source_url: str

    @computed_field
    @property
    def audio_url(self) -> str:
        return f"/api/v1/tracks/{self.id}/audio"


class TrackListResponse(BaseModel):
    items: list[TrackResponse]
    total: int
    limit: int
    offset: int

class SimilarTrackItem(BaseModel):
    track: TrackResponse
    score: int

class SimilarTracksResponse(BaseModel):
    items: list[SimilarTrackItem]
    total: int
    limit: int
    offset: int


class PopularTrackItem(BaseModel):
    track: TrackResponse
    completed_count: int


class PopularTracksResponse(BaseModel):
    items: list[PopularTrackItem]
    total: int
    limit: int
    offset: int


class CatalogError(BaseModel):
    code: str
    message: str
    details: dict[str, str]

class CatalogErrorResponse(BaseModel):
    error: CatalogError
