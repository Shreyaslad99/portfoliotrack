from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.core.config import get_settings


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "auth_service"}


def test_register_success(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "Alice@Example.com",
            "full_name": "Alice Investor",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and len(body["access_token"]) > 10
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["full_name"] == "Alice Investor"
    assert "hashed_password" not in body["user"]


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    payload = {
        "email": "dup@example.com",
        "full_name": "Dup User",
        "password": "StrongPassword123!",
    }
    first = client.post("/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/auth/register", json=payload)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == 409


def test_register_validation_error_short_password(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "short@example.com",
            "full_name": "Short Pass",
            "password": "123",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Validation error"


def test_login_success_and_me_endpoint(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "bob@example.com",
            "full_name": "Bob Trader",
            "password": "SecurePass99!",
        },
    )

    login_resp = client.post(
        "/auth/login",
        json={"email": "bob@example.com", "password": "SecurePass99!"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "bob@example.com"
    assert me_resp.json()["full_name"] == "Bob Trader"


def test_login_invalid_credentials_returns_401(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={
            "email": "carol@example.com",
            "full_name": "Carol Client",
            "password": "RightPassword1!",
        },
    )

    wrong_pw = client.post(
        "/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword1!"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "RightPassword1!"},
    )
    assert unknown_email.status_code == 401


def test_me_missing_or_invalid_token_returns_401(client: TestClient) -> None:
    missing = client.get("/auth/me")
    assert missing.status_code == 401

    bad_token = client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad_token.status_code == 401


def test_me_expired_token_returns_401(client: TestClient) -> None:
    settings = get_settings()
    expired_payload = {
        "sub": "1",
        "email": "expired@example.com",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }
    expired_token = jwt.encode(
        expired_payload,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert response.status_code == 401


def test_me_nonexistent_user_returns_401(client: TestClient) -> None:
    settings = get_settings()
    orphan_payload = {
        "sub": "99999",
        "email": "ghost@example.com",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
    }
    orphan_token = jwt.encode(
        orphan_payload,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {orphan_token}"})
    assert response.status_code == 401
