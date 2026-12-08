import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class Playback(Base):
    """Состояние отдельного воспроизведения трека пользователем."""

    __tablename__ = "playbacks"

    __table_args__ = (
        CheckConstraint(
            "last_sequence >= 0",
            name="ck_playbacks_sequence_nonnegative"
        ),
        CheckConstraint(
            "position_ms >= 0",
            name="ck_playbacks_position_nonnegative"
        ),
        CheckConstraint(
            "listened_ms >= 0",
            name="ck_playbacks_listened_nonnegative"
        ),
        CheckConstraint(
            "last_event_type IN ('start', 'progress', 'completed', 'stop')",
            name="ck_playbacks_event_type"
        ),
        CheckConstraint(
            "is_completed = (last_event_type = 'completed')",
            name="ck_playbacks_completed_state"
        ),
        CheckConstraint(
            "is_closed = (last_event_type IN ('completed', 'stop'))",
            name="ck_playbacks_closed_state"
        ),
        CheckConstraint(
            "is_completed = (completed_at IS NOT NULL)",
            name="ck_playbacks_completed_at"
        ),
        Index(
            "ix_playbacks_user_started_at",
            "user_id",
            "started_at"
        ),
        Index(
            "ix_playbacks_track_completed_at",
            "track_id",
            "completed_at"
        )
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"))
    track_id: Mapped[str] = mapped_column(String(128), ForeignKey("tracks.id"))

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    last_sequence: Mapped[int] = mapped_column(Integer, default=0)
    position_ms: Mapped[int] = mapped_column(Integer, default=0)
    listened_ms: Mapped[int] = mapped_column(BigInteger, default=0)

    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    last_event_type: Mapped[str] = mapped_column(String(9), default="start")

class ListeningEvent(Base):
    """Принятое событие прослушивания трека."""

    __tablename__ = "listening_events"

    __table_args__ = (
        UniqueConstraint(
            "playback_id",
            "sequence",
            name="uq_listening_events_playback_sequence"
        ),
        CheckConstraint(
            "sequence >= 0",
            name="ck_listening_events_sequence_nonnegative"
        ),
        CheckConstraint(
            "position_ms >= 0",
            name="ck_listening_events_position_nonnegative"
        ),
        CheckConstraint(
            "listened_ms >= 0",
            name="ck_listening_events_listened_nonnegative"
        ),
        CheckConstraint(
            "type IN ('start', 'progress', 'completed', 'stop')",
            name="ck_listening_events_type"
        ),
        CheckConstraint(
            "(type = 'start' AND sequence = 0 "
            "AND position_ms = 0 AND listened_ms = 0) "
            "OR (type <> 'start' AND sequence > 0)",
            name="ck_listening_events_start"
        )
    )

    event_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    playback_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("playbacks.id", ondelete="CASCADE"))

    sequence: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(9))
    position_ms: Mapped[int] = mapped_column(Integer)
    listened_ms: Mapped[int] = mapped_column(BigInteger)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())