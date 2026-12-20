"""Populate an empty test database and audio directory for a load test."""

import argparse
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_engine
from app.models.listening import ListeningEvent, Playback
from app.models.track import Track
from app.models.user import User


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracks", type=int, default=100)
    parser.add_argument("--playbacks", type=int, default=1000)
    parser.add_argument("--audio-bytes", type=int, default=1024 * 1024)
    args = parser.parse_args()
    if args.tracks < 2 or args.playbacks < args.tracks or args.audio_bytes < 1:
        parser.error("Need at least two tracks, one playback per track and positive audio size")

    root = get_settings().audio_root
    with Session(get_engine()) as db:
        for model in (Track, User, Playback, ListeningEvent):
            if db.scalar(select(func.count()).select_from(model)):
                parser.error("Use a fresh, empty test database")
        if root.exists() and (not root.is_dir() or any(root.iterdir())):
            parser.error("AUDIO_ROOT must be an empty test directory")
        root.mkdir(parents=True, exist_ok=True)

        # Synthetic bytes exercise HTTP streaming and disk I/O, not MP3 decoding.
        block = bytes(range(256)) * 256
        tracks = []
        for index in range(args.tracks):
            track_id = f"load-{index:05d}"
            filename = f"{track_id}.mp3"
            with (root / filename).open("xb") as audio:
                remaining = args.audio_bytes
                while remaining:
                    chunk = block[:min(remaining, len(block))]
                    audio.write(chunk)
                    remaining -= len(chunk)
            tracks.append(Track(
                id=track_id, title=f"Load track {index}", artist=f"Artist {index % 10}",
                album=f"Album {index % 20}", genre=f"Genre {index % 5}",
                duration_ms=180_000, cover_url=None, audio_file=f"audio/{filename}",
                license="Synthetic test data", license_url="https://example.com/",
                source_url="https://example.com/",
            ))
        user = User(email="load-fixture@example.com", password_hash=hash_password(secrets.token_urlsafe(32)))
        db.add_all([user, *tracks])
        db.flush()

        now = datetime.now(UTC)
        playbacks = [
            Playback(
                id=uuid4(), user_id=user.id, track_id=tracks[index % args.tracks].id,
                started_at=now - timedelta(seconds=180), last_event_at=now, completed_at=now,
                last_sequence=1, position_ms=180_000, listened_ms=180_000,
                is_completed=True, is_closed=True, last_event_type="completed",
            )
            for index in range(args.playbacks)
        ]
        db.add_all(playbacks)
        db.flush()
        db.add_all([
            event
            for playback in playbacks
            for event in (
                ListeningEvent(
                    event_id=uuid4(), playback_id=playback.id, sequence=0, type="start",
                    position_ms=0, listened_ms=0, created_at=playback.started_at,
                ),
                ListeningEvent(
                    event_id=uuid4(), playback_id=playback.id, sequence=1, type="completed",
                    position_ms=180_000, listened_ms=180_000, created_at=now,
                ),
            )
        ])
        db.commit()
    print(f"Seeded {args.tracks} tracks, {args.playbacks} completions, {args.audio_bytes} bytes per audio file")


if __name__ == "__main__":
    main()
