import json
import os
import re
import sys

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.track import Track

FIELDS = ["id", "title", "artist", "album", "genre", "duration_ms",
          "cover_url", "audio_file", "license", "license_url", "source_url"]
REQUIRED = ["id", "title", "artist", "genre", "duration_ms",
            "audio_file", "license", "license_url", "source_url"]
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,128}")


def is_valid(item):
    if not isinstance(item, dict):
        return False
    if any(not item.get(field) for field in REQUIRED):
        return False
    if not ID_PATTERN.fullmatch(str(item["id"])):
        return False
    duration = item["duration_ms"]
    return isinstance(duration, int) and not isinstance(duration, bool) and duration > 0


def import_tracks(session, items):
    stats = {"added": 0, "updated": 0, "unchanged": 0, "skipped": 0}
    for item in items:
        if not is_valid(item):
            print(f"Пропущен неверный трек: {item}")
            stats["skipped"] += 1
            continue

        data = {field: item.get(field) for field in FIELDS}
        track = session.get(Track, data["id"])
        if track is None:
            session.add(Track(**data))
            stats["added"] += 1
        elif any(getattr(track, field) != value for field, value in data.items()):
            for field, value in data.items():
                setattr(track, field, value)
            stats["updated"] += 1
        else:
            stats["unchanged"] += 1

    session.commit()
    return stats


def main():
    with open(sys.argv[1], encoding="utf-8") as file:
        items = json.load(file)

    engine = create_engine(os.environ["DATABASE_URL"])
    with Session(engine) as session:
        stats = import_tracks(session, items)

    print(
        f"Добавлено: {stats['added']}, обновлено: {stats['updated']}, "
        f"без изменений: {stats['unchanged']}, пропущено: {stats['skipped']}"
    )


if __name__ == "__main__":
    main()
