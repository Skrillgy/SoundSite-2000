import httpx
import pytest

from scripts.load_test import Request, Sample, check_response, measure, percentile, summarize


def test_summary_includes_http_and_network_failures():
    result = summarize([
        Sample("catalog", 10, 200, 100),
        Sample("catalog", 20, 500, 20, "HTTP 500, expected 200"),
        Sample("catalog", 30, None, 0, "ReadTimeout"),
    ])
    assert result["requests"] == 3
    assert result["errors"] == 2
    assert result["status_counts"] == {"200": 1, "500": 1, "network_error": 1}
    assert result["error_counts"] == {"HTTP 500, expected 200": 1, "ReadTimeout": 1}
    assert result["mean_ms"] == 20
    assert result["p50_ms"] == 20
    assert result["p95_ms"] == 30
    assert result["response_bytes"] == 120
    assert percentile([7], 99) == 7


def test_measure_range_checks_status_headers_and_actual_bytes():
    request = Request("audio_range", "/audio", 206, "bytes=0-3")

    def handler(http_request):
        assert http_request.headers["range"] == "bytes=0-3"
        return httpx.Response(206, content=b"abcd", headers={
            "content-length": "4", "content-type": "audio/mpeg",
            "accept-ranges": "bytes", "cache-control": "private, no-store",
            "content-range": "bytes 0-3/8",
        })

    with httpx.Client(base_url="http://test", transport=httpx.MockTransport(handler)) as client:
        sample = measure(client, request, "track-001", 8, 4)
        assert sample.error is None
        assert sample.size == 4
        assert sample.status == 206
        assert sample.elapsed_ms >= 0

    response = handler(httpx.Request("GET", "http://test/audio", headers={"Range": "bytes=0-3"}))
    response.headers["content-range"] = "bytes 1-4/8"
    assert check_response(request, response, "track-001", 8, 4) == "Unexpected Content-Range"
    response.headers["content-length"] = "8"
    assert check_response(request, response, "track-001", 8, 4) == "Unexpected audio length"


def test_measure_records_network_error():
    def handler(request):
        raise httpx.ReadTimeout("timeout", request=request)

    with httpx.Client(base_url="http://test", transport=httpx.MockTransport(handler)) as client:
        sample = measure(client, Request("catalog", "/tracks"), "track-001", 8, 4)
        assert sample.error == "ReadTimeout"
        assert sample.status is None


@pytest.mark.parametrize("data", [
    {"track_id": "track-001", "audio_url": "/api/v1/tracks/track-001/audio", "duration_ms": 100},
    {"track_id": "track-002", "audio_url": "/api/v1/tracks/track-002/audio", "duration_ms": 0},
    {"track_id": "track-002", "audio_url": "/api/v1/tracks/track-002/audio", "duration_ms": 100,
     "title": "Leaked title"},
])
def test_sound_blind_response_validation(data):
    request = Request("sound_blind", "/sound-blind/next")
    response = httpx.Response(200, json=data)
    assert check_response(request, response, "track-001", 8, 4) == "Invalid Sound Blind selection"


def test_recommendations_must_contain_positive_scores():
    request = Request("popular", "/recommendations/popular")
    page = {"items": [{"track": {"id": "track-001"}, "score": 1}], "total": 1, "limit": 20, "offset": 0}
    assert check_response(request, httpx.Response(200, json=page), "track-001", 8, 4) is None
    page["items"][0]["score"] = 0
    assert check_response(request, httpx.Response(200, json=page), "track-001", 8, 4) == "Invalid recommendation item"
