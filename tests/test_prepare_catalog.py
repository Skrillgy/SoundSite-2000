import json

import pytest

from scripts.prepare_catalog import DEMO, prepare_catalog


def row(key="123"):
    return {
        "id": f"jamendo:{key}", "source_id": key, "download_allowed": "True",
        "title": "Song", "artist": "A &amp; B", "album": "", "genre": "pop",
        "duration": "212", "cover_url": "", "license": "CC BY 3.0",
        "license_url": "https://creativecommons.org/licenses/by/3.0/",
        "source_url": f"https://www.jamendo.com/track/{key}",
    }

@pytest.mark.parametrize("cover_url", [
    "",
    "https://example.com/cover.jpg",
])
def test_catalog_uses_actual_filename(tmp_path, cover_url):
    (tmp_path / "jamendo-123-my-song.mp3").write_bytes(b"audio")
    tracks, skipped = prepare_catalog([dict(row(), cover_url=cover_url)], tmp_path)
    assert not skipped
    track, = tracks
    assert track["id"] == "jamendo-123"
    assert track["audio_file"] == "audio/jamendo-123-my-song.mp3"
    assert track["artist"] == "A & B"
    assert track["cover_url"] is None
    assert track["duration_ms"] == 212000


def test_demo_keeps_id_and_release_duration(tmp_path):
    (tmp_path / f"{DEMO}.mp3").write_bytes(b"audio")
    release = [{"audio_file": f"audio/{DEMO}.mp3", "duration_ms": 212023}]
    (tmp_path / "tracks.json").write_text(json.dumps(release), encoding="utf-8")
    tracks, _ = prepare_catalog([row("1204669")], tmp_path)
    assert tracks[0]["id"] == DEMO
    assert tracks[0]["duration_ms"] == 212023


def test_catalog_reports_unavailable_tracks(tmp_path):
    for name in ["1-a", "2-a", "2-b"]:
        (tmp_path / f"jamendo-{name}.mp3").write_bytes(b"audio")
    (tmp_path / "jamendo-3-a.mp3").touch()
    rows = [dict(row("1"), download_allowed="False"), row("2"), row("3"), row("4")]
    tracks, skipped = prepare_catalog(rows, tmp_path)
    assert tracks == []
    assert [item[0] for item in skipped] == [r["id"] for r in rows]


@pytest.mark.parametrize("rows", [[row(), row()], [row("../bad")], [dict(row(), id="other")]])
def test_catalog_rejects_bad_ids(rows, tmp_path):
    with pytest.raises(ValueError):
        prepare_catalog(rows, tmp_path)

@pytest.mark.parametrize(
    "catalog_name",
    ["catalog.json", "catalog_with_covers.json"],
)
def test_catalog_preserves_existing_cover(tmp_path, catalog_name):
    cover_url = "https://usercontent.jamendo.com/cover.jpg"

    (tmp_path / "jamendo-123-my-song.mp3").write_bytes(b"audio")

    existing_catalog = [{
        "id": "jamendo-123",
        "cover_url": cover_url,
    }]

    (tmp_path / catalog_name).write_text(
        json.dumps(existing_catalog),
        encoding="utf-8",
    )

    tracks, skipped = prepare_catalog([row()], tmp_path)

    assert not skipped
    assert len(tracks) == 1
    assert tracks[0]["cover_url"] == cover_url