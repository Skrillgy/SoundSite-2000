"""Run a bounded, mixed HTTP workload against a test SoundSite API."""

import argparse
import json
import math
import os
import re
import secrets
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx


@dataclass(frozen=True)
class Request:
    name: str
    path: str
    status: int = 200
    range_header: str | None = None


@dataclass(frozen=True)
class Sample:
    name: str
    elapsed_ms: float
    status: int | None
    size: int
    error: str | None = None


def check_response(request: Request, response: httpx.Response, track_id: str, audio_size: int, range_size: int) -> str | None:
    if response.status_code != request.status:
        return f"HTTP {response.status_code}, expected {request.status}"
    if request.name.startswith("audio_"):
        size = range_size if request.range_header else audio_size
        if len(response.content) != size or response.headers.get("content-length") != str(size):
            return "Unexpected audio length"
        if response.headers.get("content-type") != "audio/mpeg":
            return "Unexpected audio Content-Type"
        if response.headers.get("accept-ranges") != "bytes" or response.headers.get("cache-control") != "private, no-store":
            return "Missing audio response headers"
        if request.range_header and response.headers.get("content-range") != f"bytes 0-{size - 1}/{audio_size}":
            return "Unexpected Content-Range"
        return None

    try:
        data = response.json()
    except ValueError:
        return "Invalid JSON"
    if not isinstance(data, dict):
        return "Expected JSON object"
    if request.name == "sound_blind":
        if (
            set(data) != {"track_id", "audio_url", "duration_ms"}
            or not isinstance(data["track_id"], str)
            or data["track_id"] == track_id
            or data["audio_url"] != f"/api/v1/tracks/{data['track_id']}/audio"
            or type(data["duration_ms"]) is not int
            or data["duration_ms"] <= 0
        ):
            return "Invalid Sound Blind selection"
        return None
    items = data.get("items")
    total = data.get("total")
    if (
        not isinstance(items, list) or type(total) is not int
        or data.get("limit") != 20 or data.get("offset") != 0
        or not 0 < len(items) <= 20 or total < len(items)
    ):
        return "Invalid or empty page; prepare representative test data"
    if request.name in ("popular", "similar"):
        if any(
            not isinstance(item, dict) or type(item.get("score")) is not int or item["score"] <= 0
            or not isinstance(item.get("track"), dict) or not item["track"].get("id")
            for item in items
        ):
            return "Invalid recommendation item"
    elif any(not isinstance(item, dict) or not item.get("id") for item in items):
        return "Invalid catalog item"
    return None


def measure(client: httpx.Client, request: Request, track_id: str, audio_size: int, range_size: int) -> Sample:
    headers = {"Range": request.range_header} if request.range_header else {}
    started = time.perf_counter()
    try:
        response = client.get(request.path, headers=headers)
    except httpx.RequestError as exc:
        return Sample(request.name, (time.perf_counter() - started) * 1000, None, 0, type(exc).__name__)
    elapsed_ms = (time.perf_counter() - started) * 1000
    error = check_response(request, response, track_id, audio_size, range_size)
    return Sample(request.name, elapsed_ms, response.status_code, len(response.content), error)


def percentile(values: list[float], percent: int) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(len(ordered) * percent / 100) - 1)], 2)


def summarize(samples: list[Sample]) -> dict:
    times = [sample.elapsed_ms for sample in samples]
    return {
        "requests": len(samples),
        "errors": sum(sample.error is not None for sample in samples),
        "status_counts": dict(Counter(str(sample.status or "network_error") for sample in samples)),
        "error_counts": dict(Counter(sample.error for sample in samples if sample.error is not None)),
        "mean_ms": round(statistics.mean(times), 2),
        "p50_ms": percentile(times, 50),
        "p95_ms": percentile(times, 95),
        "p99_ms": percentile(times, 99),
        "max_ms": round(max(times), 2),
        "response_bytes": sum(sample.size for sample in samples),
    }


def login(client: httpx.Client) -> str:
    token = os.environ.get("LOAD_TEST_TOKEN")
    if token:
        return token
    credentials = {
        "email": f"load-{uuid4().hex}@example.com",
        "password": secrets.token_urlsafe(32),
    }
    client.post("/api/v1/auth/register", json=credentials).raise_for_status()
    response = client.post("/api/v1/auth/login", json=credentials)
    response.raise_for_status()
    return response.json()["access_token"]


def run(args: argparse.Namespace) -> dict:
    with httpx.Client(base_url=args.base_url, timeout=args.timeout, trust_env=False) as setup:
        setup.get("/api/v1/health").raise_for_status()
        token = login(setup)
        setup.headers["Authorization"] = f"Bearer {token}"
        catalog = setup.get("/api/v1/tracks?limit=20&offset=0")
        catalog.raise_for_status()
        catalog_data = catalog.json()
        if not catalog_data["items"]:
            raise ValueError("Catalog is empty; seed test data first")
        track_id = args.track_id or catalog_data["items"][0]["id"]
        if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", track_id) is None:
            raise ValueError("Invalid track id")
        audio_path = f"/api/v1/tracks/{track_id}/audio"
        audio = setup.head(audio_path)
        audio.raise_for_status()
        audio_size = int(audio.headers["content-length"])
        if audio_size <= 0:
            raise ValueError("Audio file is empty")
        range_size = min(args.range_bytes, audio_size)

    requests = [
        Request("catalog", "/api/v1/tracks?limit=20&offset=0"),
        Request("popular", "/api/v1/recommendations/popular?limit=20&offset=0"),
        Request("similar", f"/api/v1/tracks/{track_id}/similar?limit=20&offset=0"),
        Request("sound_blind", f"/api/v1/sound-blind/next?exclude_track_id={track_id}"),
        Request("audio_range", audio_path, 206, f"bytes=0-{range_size - 1}"),
        Request("audio_full", audio_path),
    ]
    with httpx.Client(
        base_url=args.base_url, timeout=args.timeout, trust_env=False,
        headers={"Authorization": f"Bearer {token}"},
        limits=httpx.Limits(max_connections=args.workers, max_keepalive_connections=args.workers),
    ) as client:
        # One unmeasured pass validates all endpoints and warms up the connection.
        for request in requests:
            sample = measure(client, request, track_id, audio_size, range_size)
            if sample.error:
                raise ValueError(f"Warm-up {request.name}: {sample.error}")

        def worker(index: int) -> list[Sample]:
            # Rotate starting endpoints so the concurrent load is mixed.
            shift = index % len(requests)
            order = requests[shift:] + requests[:shift]
            return [
                measure(client, request, track_id, audio_size, range_size)
                for _ in range(args.iterations)
                for request in order
            ]

        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            groups = list(executor.map(worker, range(args.workers)))
        duration = time.perf_counter() - started

    samples = [sample for group in groups for sample in group]
    total = summarize(samples)
    return {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "parameters": {
            "base_url": args.base_url, "workers": args.workers, "iterations_per_worker": args.iterations,
            "timeout_seconds": args.timeout, "catalog_total": catalog_data["total"],
            "track_id": track_id, "audio_bytes": audio_size, "range_bytes": range_size,
            "warmup_requests": len(requests), "p95_limit_ms": args.p95_limit_ms,
        },
        "duration_seconds": round(duration, 3),
        "requests_per_second": round(len(samples) / duration, 2),
        "total": total,
        "endpoints": {
            request.name: summarize([sample for sample in samples if sample.name == request.name])
            for request in requests
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=10)
    parser.add_argument("--track-id")
    parser.add_argument("--range-bytes", type=int, default=256 * 1024)
    parser.add_argument("--p95-limit-ms", type=float, default=1000)
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    if (
        not 1 <= args.workers <= 100 or args.iterations < 1 or args.range_bytes < 1
        or not math.isfinite(args.timeout) or args.timeout <= 0
        or not math.isfinite(args.p95_limit_ms) or args.p95_limit_ms <= 0
    ):
        parser.error("Invalid load parameters (workers must be between 1 and 100)")
    return args


def main() -> int:
    args = parse_args()
    try:
        report = run(args)
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        print(f"Load test setup failed: {exc}")
        return 2
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)
    return int(
        report["total"]["errors"] > 0
        or any(item["p95_ms"] > args.p95_limit_ms for item in report["endpoints"].values())
    )


if __name__ == "__main__":
    raise SystemExit(main())
