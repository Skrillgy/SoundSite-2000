import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import favorite, playlist
from app.models.listening import ListeningEvent, Playback
from app.models.track import Track
from app.models.user import User

@pytest.fixture
def listening_session():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()

@pytest.fixture
def listening_user(listening_session):
    user = User(
        email="listener@example.com",
        password_hash="test-password-hash"
    )

    listening_session.add(user)
    listening_session.commit()

    return user

@pytest.fixture
def listening_track(listening_session):
    track = Track(
        id="track-001",
        title="Test Track",
        artist="Test Artist",
        album="Test Album",
        genre="rock",
        duration_ms=200000,
        cover_url=None,
        audio_file="audio/track-001.mp3",
        license="CC BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        source_url="https://example.com/track-001"
    )

    listening_session.add(track)
    listening_session.commit()

    return track

def test_create_playback(
    listening_session,
    listening_user,
    listening_track
):
    playback_id = uuid.uuid4()

    playback = Playback(
        id=playback_id,
        user_id=listening_user.id,
        track_id=listening_track.id
    )

    listening_session.add(playback)
    listening_session.commit()

    saved = listening_session.get(Playback, playback_id)

    assert saved is not None
    assert saved.id == playback_id
    assert saved.user_id == listening_user.id
    assert saved.track_id == listening_track.id

    assert saved.last_sequence == 0
    assert saved.position_ms == 0
    assert saved.listened_ms == 0
    assert saved.is_completed is False
    assert saved.is_closed is False
    assert saved.last_event_type == "start"
    assert saved.completed_at is None
    assert saved.started_at is not None
    assert saved.last_event_at is not None

@pytest.fixture
def playback(listening_session, listening_user, listening_track):
    playback = Playback(
        id=uuid.uuid4(),
        user_id=listening_user.id,
        track_id=listening_track.id
    )

    listening_session.add(playback)
    listening_session.commit()

    return playback


def make_event(playback_id, **overrides):
    values = {
        "event_id": uuid.uuid4(),
        "playback_id": playback_id,
        "sequence": 0,
        "type": "start",
        "position_ms": 0,
        "listened_ms": 0
    }

    values.update(overrides)

    return ListeningEvent(**values)

def test_store_listening_events(listening_session, playback):
    playback_id = playback.id

    events = [
        make_event(playback_id),
        make_event(
            playback_id,
            sequence=1,
            type="progress",
            position_ms=30000,
            listened_ms=30000,
        ),
        make_event(
            playback_id,
            sequence=2,
            type="progress",
            position_ms=10000,
            listened_ms=30000,
        ),
        make_event(
            playback_id,
            sequence=3,
            type="completed",
            position_ms=140000,
            listened_ms=160000
        )
    ]

    listening_session.add_all(events)
    listening_session.commit()

    saved = listening_session.scalars(
        select(ListeningEvent)
        .where(ListeningEvent.playback_id == playback_id)
        .order_by(ListeningEvent.sequence)
    ).all()

    assert len(saved) == 4
    assert [item.sequence for item in saved] == [0, 1, 2, 3]
    assert [item.type for item in saved] == [
        "start", "progress", "progress", "completed"
    ]

    assert saved[2].position_ms < saved[1].position_ms
    assert saved[2].listened_ms == saved[1].listened_ms
    assert saved[3].listened_ms == 160000
    assert all(item.created_at is not None for item in saved)


@pytest.mark.parametrize(
    "event_type,is_completed,is_closed",
    [
        ("progress", False, False),
        ("completed", True, True),
        ("stop", False, True),
    ]
)
def test_playback_state(
    listening_session,
    playback,
    event_type,
    is_completed,
    is_closed
):
    playback_id = playback.id
    now = datetime.now(timezone.utc)

    playback.last_sequence = 1
    playback.position_ms = 160000 if is_completed else 30000
    playback.listened_ms = 160000 if is_completed else 30000
    playback.last_event_type = event_type
    playback.last_event_at = now
    playback.is_completed = is_completed
    playback.is_closed = is_closed
    playback.completed_at = now if is_completed else None

    listening_session.commit()

    saved = listening_session.get(Playback, playback_id)

    assert saved.last_sequence == 1
    assert saved.last_event_type == event_type
    assert saved.is_completed is is_completed
    assert saved.is_closed is is_closed
    assert (saved.completed_at is not None) is is_completed

def test_duplicate_event_id(listening_session, playback):
    event_id = uuid.uuid4()
    playback_id = playback.id

    first = make_event(playback_id, event_id=event_id)

    listening_session.add(first)
    listening_session.commit()
    listening_session.expunge(first)

    duplicate = make_event(
        playback_id,
        event_id=event_id,
        sequence=1,
        type="progress"
    )

    listening_session.add(duplicate)

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()


def test_duplicate_sequence(listening_session, playback):
    playback_id = playback.id

    listening_session.add(make_event(playback_id))
    listening_session.commit()

    listening_session.add(make_event(playback_id))

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()


def test_independent_playbacks(
    listening_session,
    listening_user,
    listening_track,
    playback
):
    second = Playback(
        id=uuid.uuid4(),
        user_id=listening_user.id,
        track_id=listening_track.id
    )

    listening_session.add(second)
    listening_session.commit()

    listening_session.add_all([
        make_event(playback.id),
        make_event(second.id)
    ])

    listening_session.commit()

    saved = listening_session.scalars(
        select(ListeningEvent)
    ).all()

    assert len(saved) == 2
    assert saved[0].playback_id != saved[1].playback_id
    assert all(item.sequence == 0 for item in saved)

@pytest.mark.parametrize(
    "overrides",
    [
        {"sequence": -1},
        {"type": "unknown"},
        {"position_ms": -1},
        {"listened_ms": -1},
        {"sequence": 1},
        {"position_ms": 1000},
        {"listened_ms": 1000},
        {"type": "progress", "sequence": 0},
        {
            "type": "progress",
            "sequence": 1,
            "position_ms": -1
        },
        {
            "type": "progress",
            "sequence": 1,
            "listened_ms": -1
        },
        {
            "type": "unknown",
            "sequence": 1
        }
    ]
)
def test_invalid_listening_event(
    listening_session,
    playback,
    overrides
):
    invalid_event = make_event(playback.id, **overrides)

    listening_session.add(invalid_event)

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()

@pytest.mark.parametrize(
    "overrides",
    [
        {"last_sequence": -1},
        {"position_ms": -1},
        {"listened_ms": -1},
        {"last_event_type": "unknown"},
        {"is_completed": True},
        {"is_closed": True},
        {"last_event_type": "stop"},
        {
            "last_event_type": "completed",
            "is_completed": True,
            "is_closed": True,
            "completed_at": None
        },
        {
            "completed_at": datetime(
                2026, 12, 7, tzinfo=timezone.utc
            )
        },
    ]
)
def test_invalid_playback(
    listening_session,
    listening_user,
    listening_track,
    overrides
):
    values = {
        "id": uuid.uuid4(),
        "user_id": listening_user.id,
        "track_id": listening_track.id
    }

    values.update(overrides)

    invalid_playback = Playback(**values)

    listening_session.add(invalid_playback)

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()

@pytest.mark.parametrize(
    "field",
    ["user_id", "track_id"]
)
def test_playback_invalid_foreign_key(
    listening_session,
    listening_user,
    listening_track,
    field
):
    values = {
        "id": uuid.uuid4(),
        "user_id": listening_user.id,
        "track_id": listening_track.id
    }

    if field == "user_id":
        values[field] = uuid.uuid4()
    else:
        values[field] = "missing-track"

    listening_session.add(Playback(**values))

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()


def test_event_without_playback(listening_session):
    listening_session.add(make_event(uuid.uuid4()))

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()

def test_delete_playback_cascades_events(
    listening_session,
    playback
):
    playback_id = playback.id

    listening_session.add(make_event(playback_id))
    listening_session.commit()

    listening_session.delete(playback)
    listening_session.commit()

    assert listening_session.get(Playback, playback_id) is None

    saved = listening_session.scalars(
        select(ListeningEvent).where(
            ListeningEvent.playback_id == playback_id
        )
    ).all()

    assert saved == []


def test_delete_user_cascades_listening_data(
    listening_session,
    listening_user,
    playback
):
    playback_id = playback.id

    listening_session.add(make_event(playback_id))
    listening_session.commit()

    listening_session.delete(listening_user)
    listening_session.commit()

    assert listening_session.get(Playback, playback_id) is None

    saved = listening_session.scalars(
        select(ListeningEvent).where(
            ListeningEvent.playback_id == playback_id
        )
    ).all()

    assert saved == []


def test_cannot_delete_track_with_playback(
    listening_session,
    listening_track,
    playback
):
    listening_session.delete(listening_track)

    with pytest.raises(IntegrityError):
        listening_session.commit()

    listening_session.rollback()