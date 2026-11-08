from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError

from tests.conftest import CREDENTIALS

URL = "/api/v1/auth/register"


def test_register_returns_201_without_password(client):
    response = client.post(URL, json=CREDENTIALS)

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "email"}
    assert str(UUID(body["id"])) == body["id"]
    assert body["email"] == CREDENTIALS["email"]


def test_duplicate_email_returns_409(client, registered_user):
    response = client.post(URL, json=CREDENTIALS)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_email_uniqueness_ignores_case(client, registered_user):
    response = client.post(URL, json={**CREDENTIALS, "email": "USER@example.com"})

    assert response.status_code == 409


def test_other_integrity_error_is_not_reported_as_duplicate(client, monkeypatch):
    # password_hash is NOT NULL: this is an integrity error unrelated to the email.
    monkeypatch.setattr("app.api.auth.hash_password", lambda _: None)

    with pytest.raises(IntegrityError, match="NOT NULL"):
        client.post(URL, json=CREDENTIALS)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": "not-an-email", "password": "correct-password"},
        {"email": "user@example.com", "password": "short"},
        {"email": "user@example.com", "password": "x" * 129},
    ],
)
def test_invalid_payload_returns_400(client, payload):
    response = client.post(URL, json=payload)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]


def test_malformed_json_returns_400(client):
    response = client.post(URL, content="{", headers={"Content-Type": "application/json"})

    assert response.status_code == 400


def test_validation_error_does_not_echo_password(client):
    response = client.post(URL, json={"email": "bad", "password": "secret-value"})

    assert "secret-value" not in response.text
