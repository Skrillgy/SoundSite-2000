from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.main import app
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
    error = response.json()["error"]
    assert error["code"] == "EMAIL_ALREADY_EXISTS"
    assert error["details"] == {}


def test_email_uniqueness_ignores_case(client, registered_user):
    response = client.post(URL, json={**CREDENTIALS, "email": "USER@example.com"})

    assert response.status_code == 409


def test_other_integrity_error_is_not_reported_as_duplicate(client, monkeypatch):
    # password_hash is NOT NULL: this is an integrity error unrelated to the email.
    monkeypatch.setattr("app.api.auth.hash_password", lambda _: None)

    with pytest.raises(IntegrityError, match="NOT NULL"):
        client.post(URL, json=CREDENTIALS)


def test_unexpected_error_returns_500(client, monkeypatch):
    monkeypatch.setattr("app.api.auth.hash_password", lambda _: None)
    # The client fixture has already installed the test database override.
    lenient_client = TestClient(app, raise_server_exceptions=False)

    response = lenient_client.post(URL, json=CREDENTIALS)

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "INTERNAL_ERROR"
    assert error["details"] == {}


@pytest.mark.parametrize(
    ("payload", "fields"),
    [
        ({}, {"email", "password"}),
        ({"email": "not-an-email", "password": "correct-password"}, {"email"}),
        ({"email": "user@example.com", "password": "short"}, {"password"}),
        ({"email": "user@example.com", "password": "x" * 129}, {"password"}),
    ],
)
def test_invalid_payload_returns_400(client, payload, fields):
    response = client.post(URL, json=payload)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert isinstance(error["details"], dict)
    assert set(error["details"]) == fields
    assert all(isinstance(message, str) and message for message in error["details"].values())


def test_malformed_json_returns_400(client):
    response = client.post(URL, content="{", headers={"Content-Type": "application/json"})

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert isinstance(error["details"], dict)


def test_validation_error_does_not_echo_password(client):
    response = client.post(URL, json={"email": "bad", "password": "secret-value"})

    assert "secret-value" not in response.text
