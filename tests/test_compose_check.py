import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from urllib.parse import urlsplit

from scripts import compose_check


class FakeServices:
    def __init__(self) -> None:
        self.mode = "success"
        self.requests = []

    def __call__(self, url: str, timeout: float) -> tuple[int, bytes]:
        self.requests.append(url)
        parsed = urlsplit(url)
        path = parsed.path

        if parsed.hostname == "api.test" and path == "/api/v1/health":
            if self.mode == "degraded":
                return 200, json.dumps(
                    {"status": "degraded", "database": "unavailable"}
                ).encode()
            return 200, json.dumps({"status": "ok", "database": "ok"}).encode()

        if parsed.hostname == "client.test" and path == "/":
            return 200, (
                '<!doctype html><html><body><div id="root"></div></body></html>'
            ).encode()

        if parsed.hostname == "client.test" and path == "/api/v1/health":
            if self.mode == "broken_proxy":
                return 502, b"Bad Gateway"
            return 200, json.dumps({"status": "ok", "database": "ok"}).encode()

        if parsed.hostname == "client.test" and path == "/api/v1/tracks":
            if self.mode == "bad_catalog":
                return 200, json.dumps({"unexpected": True}).encode()
            return 200, json.dumps(
                {"items": [], "total": 0, "limit": 1, "offset": 0}
            ).encode()

        return 404, b"Not Found"


class ComposeCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.services = FakeServices()

    def run_script(self) -> tuple[int, str]:
        output = io.StringIO()

        with (
            patch.object(compose_check, "fetch", side_effect=self.services),
            patch(
                "sys.argv",
                [
                    "compose_check.py",
                    "--api-url",
                    "http://api.test",
                    "--client-url",
                    "http://client.test",
                ],
            ),
            redirect_stdout(output),
        ):
            exit_code = compose_check.main()

        return exit_code, output.getvalue()

    def test_successful_launch(self) -> None:
        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 0)
        self.assertIn("Все проверки запуска пройдены.", output)
        self.assertEqual(
            self.services.requests,
            [
                "http://api.test/api/v1/health",
                "http://client.test/",
                "http://client.test/api/v1/health",
                "http://client.test/api/v1/tracks?limit=1",
            ],
        )

    def test_rejects_degraded_api(self) -> None:
        self.services.mode = "degraded"

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn("status=ok и database=ok", output)

    def test_rejects_broken_client_proxy(self) -> None:
        self.services.mode = "broken_proxy"

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn("ожидался HTTP 200, получен HTTP 502", output)

    def test_rejects_unexpected_catalog(self) -> None:
        self.services.mode = "bad_catalog"

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn("каталог API вернул", output)


if __name__ == "__main__":
    unittest.main()
