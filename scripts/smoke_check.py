import argparse
import math
import secrets
from uuid import UUID, uuid4

import httpx

def positive_timeout(value: str) -> float:
    try:
        timeout = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError('Тайм-аут должен быть числом.') from None

    if not math.isfinite(timeout) or timeout <= 0:
        raise argparse.ArgumentTypeError('Тайм-аут должен быть конечным числом больше нуля.')

    return timeout

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Проверка основных сценариев SoundSite-2000.')
    parser.add_argument(
        '--base-url',
        default='http://localhost:8000',
        help='Адрес сервера без /api/v1 (по умолчанию: %(default)s).'
    )
    parser.add_argument(
        '--timeout',
        type=positive_timeout,
        default=5.0,
        help='Тайм-аут сетевых операций в секундах (по умолчанию: %(default)s).'
    )
    return parser.parse_args()

class SmokeCheckError(Exception):
    """Ответ сервера не соответствует ожидаемому результату."""

def register_user(client: httpx.Client, credentials: dict[str, str]) -> str:
    response = client.post('/api/v1/auth/register', json=credentials)

    if response.status_code != 201:
        raise SmokeCheckError(
            'Регистрация: ожидался HTTP 201, '
            f'получен HTTP {response.status_code}.'
        )

    try:
        data = response.json()
    except ValueError:
        raise SmokeCheckError('Регистрация: сервер вернул некорректный JSON.') from None

    if not isinstance(data, dict):
        raise SmokeCheckError('Регистрация: ожидался JSON-объект.')

    if data.get('email') != credentials['email']:
        raise SmokeCheckError('Регистрация: email в ответе не совпадает с отправленным.')

    user_id = data.get('id')

    if not isinstance(user_id, str):
        raise SmokeCheckError('Регистрация: поле id отсутствует или не является строкой.')

    try:
        parsed_id = UUID(user_id)
    except ValueError:
        raise SmokeCheckError('Регистрация: поле id не является UUID.') from None

    if str(parsed_id) != user_id:
        raise SmokeCheckError(
            'Регистрация: UUID должен быть в стандартном формате '
            'с дефисами и в нижнем регистре.'
        )

    print('[OK] Регистрация пользователя')
    return user_id

def login_user(client: httpx.Client, credentials: dict[str, str]) -> str:
    response = client.post('/api/v1/auth/login', json=credentials)

    if response.status_code != 200:
        raise SmokeCheckError(
            'Вход: ожидался HTTP 200, '
            f'получен HTTP {response.status_code}.'
        )

    try:
        data = response.json()
    except ValueError:
        raise SmokeCheckError('Вход: сервер вернул некорректный JSON.') from None

    if not isinstance(data, dict):
        raise SmokeCheckError('Вход: ожидался JSON-объект.')

    token = data.get('access_token')

    if not isinstance(token, str) or not token.strip():
        raise SmokeCheckError('Вход: access_token отсутствует или является пустой строкой.')

    if data.get('token_type') != 'Bearer':
        raise SmokeCheckError('Вход: ожидался token_type со значением Bearer.')

    expires_in = data.get('expires_in')

    if type(expires_in) is not int or expires_in <= 0:
        raise SmokeCheckError('Вход: expires_in должен быть положительным целым числом.')

    print('[OK] Вход и получение токена')
    return token

def check_profile(
    client: httpx.Client,
    token: str,
    expected_id: str,
    expected_email: str
) -> None:
    response = client.get(
        '/api/v1/users/me',
        headers={'Authorization': f'Bearer {token}'}
    )

    if response.status_code != 200:
        raise SmokeCheckError(
            'Профиль: ожидался HTTP 200, '
            f'получен HTTP {response.status_code}.'
        )

    try:
        data = response.json()
    except ValueError:
        raise SmokeCheckError('Профиль: сервер вернул некорректный JSON.') from None

    if not isinstance(data, dict):
        raise SmokeCheckError('Профиль: ожидался JSON-объект.')

    if data.get('id') != expected_id:
        raise SmokeCheckError('Профиль: id не совпадает с id зарегистрированного пользователя.')

    if data.get('email') != expected_email:
        raise SmokeCheckError('Профиль: email не совпадает с email зарегистрированного пользователя.')

    print('[OK] Получение своего профиля по Bearer-токену')

def check_unauthorized(client: httpx.Client) -> None:
    response = client.get('/api/v1/users/me')

    if response.status_code != 401:
        raise SmokeCheckError(
            'Доступ без авторизации: ожидался HTTP 401, '
            f'получен HTTP {response.status_code}.'
        )

    print('[OK] Доступ к профилю без авторизации запрещён')

def main() -> int:
    args = parse_args()

    email = f'smoke-{uuid4().hex}@example.com'
    password = f'Smoke-Aa1-{secrets.token_urlsafe(24)}'
    credentials = {'email': email, 'password': password}

    print(f'Сервер: {args.base_url}')
    print(f'Тайм=аут: {args.timeout} с')
    print(f'Тестовый пользователь: {email}')

    try:
        with httpx.Client(
            base_url=args.base_url,
            timeout=args.timeout,
            follow_redirects=False
        ) as client:
            user_id = register_user(client, credentials)
            token = login_user(client, credentials)

            client.cookies.clear()

            check_profile(client, token, expected_id=user_id, expected_email=email)
            check_unauthorized(client)

    except httpx.TimeoutException:
        print('[FAIL] Превышено время ожидания ответа сервера.')
        return 1

    except httpx.RequestError:
        print(
            '[FAIL] Не удалось выполнить HTTP-запрос. '
            'Проверь запуск сервера и адрес --base-url.'
        )
        return 1

    except SmokeCheckError as error:
        print(f'[FAIL] {error}')
        return 1

    print('Все проверки авторизации пройдены.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())