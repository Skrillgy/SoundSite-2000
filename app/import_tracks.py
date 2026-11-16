import json
import re
import sys

from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models.track import Track

FIELDS = ["id", "title", "artist", "album", "genre", "duration_ms",
          "cover_url", "audio_file", "license", "license_url", "source_url"]
REQUIRED = ["id", "title", "artist", "genre", "duration_ms",
            "audio_file", "license", "license_url", "source_url"]
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,128}")

TEXT_LIMITS = {
    field: Track.__table__.columns[field].type.length
    for field in FIELDS
    if field != "duration_ms"
}


def is_valid(item):
    if not isinstance(item, dict):
        return False
    if any(not item.get(field) for field in REQUIRED):
        return False

    for field, max_length in TEXT_LIMITS.items():
        value = item.get(field)
        if value is not None and(
            not isinstance(value, str) or len(value) > max_length or "\x00" in value
        ):
            return False

    if ID_PATTERN.fullmatch(item["id"]) is None:
        return False

    duration = item["duration_ms"]
    return type(duration) is int and 0 < duration <= 2_147_483_647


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

    with Session(get_engine()) as session:
        stats = import_tracks(session, items)

    print(
        f"Добавлено: {stats['added']}, обновлено: {stats['updated']}, "
        f"без изменений: {stats['unchanged']}, пропущено: {stats['skipped']}"
    )


if __name__ == "__main__":
    main()
