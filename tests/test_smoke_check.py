import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import httpx

from scripts import smoke_check

class SmokeCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.user_id = '550e8400-e29b-41d4-a716-446655440000'
        self.token = 'test-access-token'
        self.credentials = {}
        self.requests = []
        self.mode = 'success'

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        route = (request.method, request.url.path)
        self.requests.append(route)

        if route == ('POST', '/api/v1/auth/register'):
            self.credentials = json.loads(request.content)
            self.assertIn('email', self.credentials)
            self.assertIn('password', self.credentials)
            self.assertIn(
                'application/json',
                request.headers.get('content-type', '')
            )

            return httpx.Response(
                201,
                json={
                    'id': self.user_id,
                    'email': self.credentials['email']
                }
            )

        if route == ('POST', '/api/v1/auth/login'):
            self.assertEqual(json.loads(request.content), self.credentials)

            return httpx.Response(
                200,
                json={
                    'access_token': self.token,
                    'token_type': 'Bearer',
                    'expires_in': 3600
                },
                headers={'Set-Cookie': 'SoundSite-2000_audio=test-cookie; Path=/'}
            )

        if route == ('GET', '/api/v1/users/me'):
            self.assertNotIn('cookie', request.headers)
            authorization = request.headers.get('authorization')

            if authorization is not None:
                self.assertEqual(authorization, f'Bearer {self.token}')
                profile_id = self.user_id

                if self.mode == 'wrong_profile':
                    profile_id = '550e8400-e29b-41d4-a716-446655440001'

                return httpx.Response(
                    200,
                    json={
                        'id': profile_id,
                        'email': self.credentials['email']
                    }
                )

            if self.mode == 'public_profile':
                return httpx.Response(
                    200,
                    json={
                        'id': self.user_id,
                        'email': self.credentials['email']
                    }
                )

            return httpx.Response(
                401,
                json={
                    'error': {
                        'code': 'UNAUTHORIZED',
                        'message': 'Требуется авторизация',
                        'details': {}
                    }
                }
            )

        self.fail(f'Неожиданный запрос: {route}')

    def run_script(self) -> tuple[int, str]:
        client = httpx.Client(
            base_url ='http://testserver',
            transport=httpx.MockTransport(self.handle_request)
        )
        self.addCleanup(client.close)
        output = io.StringIO()

        with (patch.object(smoke_check.httpx, 'Client', return_value=client),
              patch('sys.argv', ['smoke_check.py', '--base-url', 'http://testserver']),
              redirect_stdout(output)):
            exit_code = smoke_check.main()

        return exit_code, output.getvalue()

    def test_successful_scenario(self) -> None:
        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 0)
        self.assertIn('Все проверки авторизации пройдены.', output)
        self.assertEqual(
            self.requests,
            [
                ('POST', '/api/v1/auth/register'),
                ('POST', '/api/v1/auth/login'),
                ('GET', '/api/v1/users/me'),
                ('GET', '/api/v1/users/me')
            ]
        )
        self.assertNotIn(self.token, output)
        self.assertNotIn(self.credentials['password'], output)

    def test_rejects_another_users_profile(self) -> None:
        self.mode = 'wrong_profile'

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn('id не совпадает', output)
        self.assertNotIn('Все проверки авторизации пройдены.', output)

    def test_rejects_profile_without_authorization(self) -> None:
        self.mode = 'public_profile'

        exit_code, output = self.run_script()

        self.assertEqual(exit_code, 1)
        self.assertIn('ожидался HTTP 401', output)
        self.assertNotIn('Все проверки авторизации пройдены.', output)