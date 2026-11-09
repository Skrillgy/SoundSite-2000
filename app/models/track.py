from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    artist: Mapped[str] = mapped_column(String(255))
    album: Mapped[str | None] = mapped_column(String(255))
    genre: Mapped[str] = mapped_column(String(64), index=True)
    duration_ms: Mapped[int] = mapped_column(Integer)
    cover_url: Mapped[str | None] = mapped_column(String(512))
    audio_file: Mapped[str] = mapped_column(String(512))
    license: Mapped[str] = mapped_column(String(64))
    license_url: Mapped[str] = mapped_column(String(512))
    source_url: Mapped[str] = mapped_column(String(512))
