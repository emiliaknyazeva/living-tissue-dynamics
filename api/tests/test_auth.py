from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth import CurrentUser
from app.auth_routes import router
from app.config import get_auth_settings


@pytest.fixture
def auth_client(monkeypatch):
    monkeypatch.setenv("APP_USERNAME", "test-user")
    monkeypatch.setenv("APP_PASSWORD", "test-password")
    monkeypatch.setenv("JWT_SECRET", "test-signing-key-only-for-auth-tests-12345")
    monkeypatch.setenv("ACCESS_TOKEN_MINUTES", "10")
    get_auth_settings.cache_clear()
    app = FastAPI()
    app.include_router(router)

    @app.get("/me")
    def me(user: CurrentUser):
        return {"username": user}

    try:
        with TestClient(app) as client:
            yield client
    finally:
        get_auth_settings.cache_clear()


def test_valid_credentials_and_bearer(auth_client):
    reply = auth_client.post("/auth/token", json={"username": "test-user", "password": "test-password"})
    assert reply.status_code == 200
    assert reply.json()["token_type"] == "bearer"
    token = reply.json()["access_token"]
    claims = jwt.decode(token, get_auth_settings().jwt_secret.get_secret_value(), algorithms=["HS256"])
    assert claims["sub"] == "test-user"
    assert claims["exp"] - claims["iat"] == 10 * 60
    result = auth_client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert result.status_code == 200
    assert result.json() == {"username": "test-user"}


def test_wrong_password(auth_client):
    reply = auth_client.post("/auth/token", json={"username": "test-user", "password": "other"})
    assert reply.status_code == 401
    assert reply.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("kind", ["absent", "malformed", "expired", "different-signing-key"])
def test_denied_bearer(auth_client, kind):
    headers = {}
    if kind == "malformed":
        headers["Authorization"] = "Bearer not-a-token"
    elif kind in ("expired", "different-signing-key"):
        settings = get_auth_settings()
        key = settings.jwt_secret.get_secret_value()
        expiry = datetime.now(timezone.utc) + timedelta(minutes=5)
        if kind == "expired":
            expiry -= timedelta(minutes=10)
        else:
            key = "separate-signing-key-only-for-tests-12345"
        token = jwt.encode({"sub": settings.username, "exp": expiry}, key, algorithm="HS256")
        headers["Authorization"] = f"Bearer {token}"
    reply = auth_client.get("/me", headers=headers)
    assert reply.status_code == 401
    assert reply.headers["WWW-Authenticate"] == "Bearer"
