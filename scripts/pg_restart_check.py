"""Check that a registered user can log in after the PostgreSQL service restarts.

Run this where ``docker compose`` works: on the host that started the stack or in
a Dev Container with the Docker socket mounted. Only the Python standard library
is used, so no project environment is required.
"""

import argparse
import json
import math
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from uuid import uuid4

DEFAULT_API_URL = "http://127.0.0.1:8000"
DEFAULT_COMPOSE_FILE = "compose.yaml"
DEFAULT_SERVICE = "db"


class CheckError(Exception):
    """The check could not be completed or a service answered unexpectedly."""


def positive_number(value: str) -> float:
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Значение должно быть числом.") from None

    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("Значение должно быть конечным числом больше нуля.")

    return number


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Проверка входа в SoundSite-2000 после перезапуска PostgreSQL."
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help="Адрес API без /api/v1 (по умолчанию: %(default)s).",
    )
    parser.add_argument(
        "--compose-file",
        default=DEFAULT_COMPOSE_FILE,
        help="Файл Docker Compose (по умолчанию: %(default)s).",
    )
    parser.add_argument(
        "--service",
        default=DEFAULT_SERVICE,
        help="Сервис базы данных для перезапуска (по умолчанию: %(default)s).",
    )
    parser.add_argument(
        "--request-timeout",
        type=positive_number,
        default=10.0,
        help="Тайм-аут одного HTTP-запроса в секундах (по умолчанию: %(default)s).",
    )
    parser.add_argument(
        "--startup-timeout",
        type=positive_number,
        default=60.0,
        help="Сколько секунд ждать восстановления API (по умолчанию: %(default)s).",
    )
    return parser.parse_args()


def parse_json(body: bytes) -> object | None:
    try:
        return json.loads(body)
    except ValueError:
        return None


def request_json(
    method: str,
    url: str,
    payload: dict | None = None,
    token: str | None = None,
    timeout: float = 10.0,
) -> tuple[int, object | None]:
    body = None
    headers = {}

    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(url, data=body, headers=headers, method=method)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, parse_json(response.read())
    except urllib.error.HTTPError as error:
        body = error.read()
        error.close()
        return error.code, parse_json(body)
    except OSError as error:
        raise CheckError(f"{method} {url}: {error}") from None


def register_user(api_url: str, credentials: dict[str, str], timeout: float) -> str:
    status, data = request_json(
        "POST", f"{api_url}/api/v1/auth/register", credentials, timeout=timeout
    )

    if status != 201:
        raise CheckError(f"Регистрация: ожидался HTTP 201, получен HTTP {status}.")

    user_id = data.get("id") if isinstance(data, dict) else None

    if not isinstance(user_id, str):
        raise CheckError("Регистрация: в ответе нет строкового поля id.")

    print("[OK] Пользователь зарегистрирован", flush=True)
    return user_id


def login_user(
    api_url: str, credentials: dict[str, str], timeout: float, label: str
) -> str:
    status, data = request_json(
        "POST", f"{api_url}/api/v1/auth/login", credentials, timeout=timeout
    )

    if status != 200:
        raise CheckError(f"{label}: ожидался HTTP 200, получен HTTP {status}.")

    token = data.get("access_token") if isinstance(data, dict) else None

    if not isinstance(token, str) or not token:
        raise CheckError(f"{label}: в ответе нет access_token.")

    print(f"[OK] {label}", flush=True)
    return token


def get_profile(api_url: str, token: str, timeout: float) -> dict:
    status, data = request_json(
        "GET", f"{api_url}/api/v1/users/me", token=token, timeout=timeout
    )

    if status != 200:
        raise CheckError(f"Профиль: ожидался HTTP 200, получен HTTP {status}.")

    if not isinstance(data, dict):
        raise CheckError("Профиль: ожидался JSON-объект.")

    return data


def restart_service(compose_file: str, service: str) -> None:
    command = ["docker", "compose", "-f", compose_file, "restart", service]
    print(f"Перезапуск: {' '.join(command)}", flush=True)

    try:
        subprocess.run(command, check=True)
    except FileNotFoundError:
        raise CheckError(
            "Не найден docker. Запустите проверку там, где доступен Docker Compose."
        ) from None
    except subprocess.CalledProcessError as error:
        raise CheckError(f"Перезапуск завершился с кодом {error.returncode}.") from None

    print(f"[OK] Сервис {service} перезапущен", flush=True)


def wait_for_api(api_url: str, deadline: float, timeout: float) -> None:
    while time.monotonic() < deadline:
        try:
            status, data = request_json(
                "GET", f"{api_url}/api/v1/health", timeout=min(timeout, 5.0)
            )
        except CheckError:
            status, data = 0, None

        if status == 200 and isinstance(data, dict) and data.get("status") == "ok":
            print("[OK] API снова отвечает после перезапуска", flush=True)
            return

        time.sleep(1)

    raise CheckError("API не восстановился за отведённое время.")


def main() -> int:
    args = parse_args()
    api_url = args.api_url.rstrip("/")
    email = f"pg-restart-{uuid4().hex}@example.com"
    credentials = {
        "email": email,
        "password": f"Restart-Aa1-{secrets.token_urlsafe(24)}",
    }

    print(f"API: {api_url}")
    print(f"Сервис: {args.service} ({args.compose_file})")
    print(f"Тестовый пользователь: {email}")

    try:
        user_id = register_user(api_url, credentials, args.request_timeout)
        old_token = login_user(
            api_url, credentials, args.request_timeout, "Вход до перезапуска"
        )

        profile = get_profile(api_url, old_token, args.request_timeout)
        if profile.get("id") != user_id:
            raise CheckError("Профиль до перезапуска: id не совпадает с зарегистрированным.")
        print("[OK] Профиль доступен по токену до перезапуска", flush=True)

        restart_service(args.compose_file, args.service)
        wait_for_api(
            api_url,
            deadline=time.monotonic() + args.startup_timeout,
            timeout=args.request_timeout,
        )

        new_token = login_user(
            api_url, credentials, args.request_timeout, "Вход после перезапуска"
        )

        profile_after = get_profile(api_url, new_token, args.request_timeout)
        if profile_after.get("id") != user_id:
            raise CheckError("Профиль после перезапуска: id не совпадает с зарегистрированным.")
        print("[OK] Пользователь сохранился в PostgreSQL", flush=True)

        old_profile = get_profile(api_url, old_token, args.request_timeout)
        if old_profile.get("id") != user_id:
            raise CheckError("Старый токен: id не совпадает с зарегистрированным.")
        print("[OK] Ранее выданный токен продолжает работать", flush=True)

    except CheckError as error:
        print(f"[FAIL] {error}")
        return 1

    except KeyboardInterrupt:
        print("[FAIL] Проверка прервана.")
        return 1

    print("Проверка PostgreSQL после перезапуска пройдена.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
