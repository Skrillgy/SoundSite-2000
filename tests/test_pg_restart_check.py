import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from scripts import pg_restart_check

USER_ID = "550e8400-e29b-41d4-a716-446655440000"


class FakeApi:
    def __init__(self) -> None:
        self.credentials = None
        self.login_calls = 0
        self.login_after_restart_ok = True
        self.register_status = 201
        self.requests = []

    def __call__(self, method, url, payload=None, token=None, timeout=10.0):
        self.requests.append((method, url))

        if url.endswith("/api/v1/auth/register"):
            if self.register_status != 201:
                return self.register_status, {"error": {"code": "INTERNAL_ERROR"}}
            self.credentials = payload
            return 201, {"id": USER_ID, "email": payload["email"]}

        if url.endswith("/api/v1/auth/login"):
            self.login_calls += 1
            if self.login_calls == 1 or self.login_after_restart_ok:
                return 200, {"access_token": f"token-{self.login_calls}"}
            return 401, {"error": {"code": "INVALID_CREDENTIALS"}}

        if url.endswith("/api/v1/users/me"):
            return 200, {"id": USER_ID, "email": self.credentials["email"]}

        if url.endswith("/api/v1/health"):
            return 200, {"status": "ok", "database": "ok"}

        raise AssertionError(f"Неожиданный запрос: {method} {url}")


class PgRestartCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.api = FakeApi()

    def run_script(self) -> tuple[int, str]:
        output = io.StringIO()

        with (
            patch.object(pg_restart_check, "request_json", side_effect=self.api),
            patch.object(pg_restart_check.subprocess, "run") as run,
            patch("sys.argv", ["pg_restart_check.py"]),
            redirect_stdout(output),
        ):
            exit_code = pg_restart_check.main()

        self.run_mock = run
        return exit_code, output.getvalue()

    def test_login_survives_database_restart(self) -> None:
        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 0)
        self.assertIn("Проверка PostgreSQL после перезапуска пройдена.", output)
        self.assertIn("Ранее выданный токен продолжает работать", output)
        self.run_mock.assert_called_once_with(
            ["docker", "compose", "-f", "compose.yaml", "restart", "db"],
            check=True,
        )
        self.assertEqual(self.api.login_calls, 2)

    def test_reports_login_failure_after_restart(self) -> None:
        self.api.login_after_restart_ok = False

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn("[FAIL] Вход после перезапуска", output)
        self.assertNotIn("Проверка PostgreSQL после перезапуска пройдена.", output)

    def test_does_not_restart_database_when_registration_fails(self) -> None:
        self.api.register_status = 500

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn("[FAIL] Регистрация", output)
        self.run_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
