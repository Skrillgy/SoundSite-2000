import argparse
import csv
import json
from html import unescape
from pathlib import Path

from app.import_tracks import is_valid

DEMO = "demo-melanie-ungar-what-is-love"


def make_track(row, filename):
    source_id = row["source_id"]
    demo = source_id == "1204669"

    track = {
        "id": DEMO if demo else f"jamendo-{source_id}",
        "title": unescape(row["title"]),
        "artist": unescape(row["artist"]),
        "album": unescape(row["album"]) or None,
        "genre": row["genre"],
        "duration_ms": int(row["duration"]) * 1000,
        "cover_url": None,
        "audio_file": f"audio/{filename}",
        "license": row["license"],
        "license_url": row["license_url"].replace(
            "http://creativecommons.org/", "https://creativecommons.org/", 1
        ),
        "source_url": row["source_url"],
    }
    if not is_valid(track):
        raise ValueError(f"Некорректная запись: {row['id']}")
    return track


def prepare_catalog(rows, audio_dir):
    release = audio_dir / "tracks.json"
    durations = {}

    covers = {}

    for source in (
        audio_dir / "catalog.json",
        audio_dir / "catalog_with_covers.json",
    ):
        if source.exists():
            for item in json.loads(
                source.read_text(encoding="utf-8-sig")
            ):
                if item.get("id") and item.get("cover_url"):
                    covers[item["id"]] = item["cover_url"]
    if release.exists():
        for item in json.loads(release.read_text(encoding="utf-8-sig")):
            durations[item["audio_file"]] = item["duration_ms"]

    tracks = []
    skipped = []
    seen = set()
    for row in rows:
        key = row["source_id"]
        if not key.isascii() or not key.isdigit() or row["id"] != f"jamendo:{key}":
            raise ValueError(f"Некорректный ID: {row['id']}")
        if key in seen:
            raise ValueError(f"Повторный ID: {key}")
        seen.add(key)
        if row["download_allowed"] != "True":
            skipped.append((row["id"], row["title"], "скачивание не разрешено"))
            continue

        pattern = f"{DEMO}.mp3" if key == "1204669" else f"jamendo-{key}-*.mp3"
        files = [p for p in audio_dir.glob(pattern) if p.is_file() and p.stat().st_size]
        if len(files) != 1:
            reason = "несколько MP3" if files else "нет непустого MP3"
            skipped.append((row["id"], row["title"], reason))
            continue
        track = make_track(row, files[0].name)
        track["cover_url"] = covers.get(track["id"])
        duration = durations.get(track["audio_file"])
        if type(duration) is int and duration > 0 and abs(duration - track["duration_ms"]) < 1000:
            track["duration_ms"] = duration
        tracks.append(track)
    return tracks, skipped


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("audio_dir", type=Path)
    args = parser.parse_args()
    if not args.audio_dir.is_dir():
        parser.error("Папка с MP3 не найдена")
    with args.csv_file.open(encoding="utf-8-sig", newline="") as source:
        tracks, skipped = prepare_catalog(csv.DictReader(source), args.audio_dir)

    report = args.audio_dir / "skipped.tsv"
    with report.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, delimiter="\t")
        writer.writerow(["id", "title", "reason"])
        writer.writerows(skipped)
    catalog = args.audio_dir / "catalog.json"
    catalog.write_text(json.dumps(tracks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Готово к импорту: {len(tracks)}, пропущено: {len(skipped)}")


if __name__ == "__main__":
    main()
