import argparse
import json
import math
import urllib.error
import urllib.request

DEFAULT_API_URL = "http://127.0.0.1:8000"
DEFAULT_CLIENT_URL = "http://127.0.0.1:8080"


class CheckError(Exception):
    """The running services do not answer as expected."""


def positive_timeout(value: str) -> float:
    try:
        timeout = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Тайм-аут должен быть числом.") from None

    if not math.isfinite(timeout) or timeout <= 0:
        raise argparse.ArgumentTypeError("Тайм-аут должен быть конечным числом больше нуля.")

    return timeout


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Проверка запуска SoundSite-2000 через Docker Compose."
    )
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help="Адрес API без /api/v1 (по умолчанию: %(default)s).",
    )
    parser.add_argument(
        "--client-url",
        default=DEFAULT_CLIENT_URL,
        help="Адрес клиента (по умолчанию: %(default)s).",
    )
    parser.add_argument(
        "--timeout",
        type=positive_timeout,
        default=5.0,
        help="Тайм-аут сетевых операций в секундах (по умолчанию: %(default)s).",
    )
    return parser.parse_args()


def fetch(url: str, timeout: float) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        body = error.read()
        error.close()
        return error.code, body
    except OSError as error:
        raise CheckError(f"{url}: {error}") from None


def fetch_ok(url: str, timeout: float) -> bytes:
    status, body = fetch(url, timeout)
    if status != 200:
        raise CheckError(f"{url}: ожидался HTTP 200, получен HTTP {status}.")
    return body


def fetch_json(url: str, timeout: float) -> dict:
    body = fetch_ok(url, timeout)
    try:
        data = json.loads(body)
    except ValueError:
        raise CheckError(f"{url}: сервер вернул некорректный JSON.") from None
    if not isinstance(data, dict):
        raise CheckError(f"{url}: ожидался JSON-объект.")
    return data


def check_api_health(api_url: str, timeout: float) -> None:
    data = fetch_json(f"{api_url}/api/v1/health", timeout)
    if data.get("status") != "ok" or data.get("database") != "ok":
        raise CheckError(
            "API: ожидался ответ status=ok и database=ok, "
            f"получен {data!r}."
        )
    print("[OK] API отвечает и подключается к PostgreSQL")


def check_client_page(client_url: str, timeout: float) -> None:
    body = fetch_ok(f"{client_url}/", timeout).decode("utf-8", errors="replace")
    if 'id="root"' not in body:
        raise CheckError("Клиент: в ответе нет корневого элемента приложения.")
    print("[OK] Клиент отдаёт страницу интерфейса")


def check_client_api(client_url: str, timeout: float) -> None:
    data = fetch_json(f"{client_url}/api/v1/health", timeout)
    if data.get("status") != "ok" or data.get("database") != "ok":
        raise CheckError(f"Клиент: прокси к API вернул {data!r}.")
    print("[OK] Клиент обращается к API через свой адрес")


def check_client_catalog(client_url: str, timeout: float) -> None:
    data = fetch_json(f"{client_url}/api/v1/tracks?limit=1", timeout)
    if not isinstance(data.get("items"), list) or type(data.get("total")) is not int:
        raise CheckError(f"Клиент: каталог API вернул {data!r}.")
    print("[OK] Каталог API доступен из клиента")


def main() -> int:
    args = parse_args()
    api_url = args.api_url.rstrip("/")
    client_url = args.client_url.rstrip("/")

    print(f"API: {api_url}")
    print(f"Клиент: {client_url}")
    print(f"Тайм-аут: {args.timeout} с")

    try:
        check_api_health(api_url, args.timeout)
        check_client_page(client_url, args.timeout)
        check_client_api(client_url, args.timeout)
        check_client_catalog(client_url, args.timeout)

    except CheckError as error:
        print(f"[FAIL] {error}")
        return 1

    print("Все проверки запуска пройдены.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
