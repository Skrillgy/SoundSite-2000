import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.import_tracks import import_tracks
from app.models.track import Track

SAMPLE = Path(__file__).parent / "data" / "tracks_sample.json"
TRACKS = json.loads(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def count_tracks(session):
    return session.scalar(select(func.count()).select_from(Track))


def test_import_adds_only_valid_tracks(session):
    stats = import_tracks(session, TRACKS)

    assert stats == {"added": 3, "updated": 0, "unchanged": 0, "skipped": 2}
    assert count_tracks(session) == 3


def test_reimport_does_not_create_duplicates(session):
    import_tracks(session, TRACKS)
    stats = import_tracks(session, TRACKS)

    assert stats == {"added": 0, "updated": 0, "unchanged": 3, "skipped": 2}
    assert count_tracks(session) == 3


def test_changed_track_is_updated(session):
    import_tracks(session, TRACKS)
    changed = dict(TRACKS[0], title="New Title")
    stats = import_tracks(session, [changed])

    assert stats["updated"] == 1
    assert session.get(Track, "track-001").title == "New Title"
    assert count_tracks(session) == 3

def test_import_skips_invalid_values_and_continues(session):
    track = TRACKS[0]
    invalid = [
        dict(track, id=123),
        dict(track, title="x" * 256),
        dict(track, album=["bad"]),
        dict(track, duration_ms=2_147_483_648),
        dict(track, title="bad\x00title")
    ]

    stats = import_tracks(session, [*invalid, track])

    assert stats == {"added": 1, "updated": 0, "unchanged": 0, "skipped": 5}
    assert count_tracks(session) == 1