import pytest
from fastapi.testclient import TestClient

from backend.app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_root(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_health(client):
    response = client.get("/api/v1/system/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_system_info(client):
    response = client.get("/api/v1/system/info")

    assert response.status_code == 200

    data = response.json()

    assert data["application"] == "SmartLib AI"
    assert data["ai_mode"] == "hybrid"
    assert data["rag_mode"] == "multimodal"


def test_readiness(client, monkeypatch):
    monkeypatch.setattr(
        "backend.app.api.v1.endpoints.system.check_database_connection",
        lambda: True,
    )

    monkeypatch.setattr(
        "backend.app.api.v1.endpoints.system.check_redis_connection",
        lambda: True,
    )

    response = client.get("/api/v1/system/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ready"
    assert data["postgresql"] == "connected"
    assert data["redis"] == "connected"


def test_readiness_failure(client, monkeypatch):
    monkeypatch.setattr(
        "backend.app.api.v1.endpoints.system.check_database_connection",
        lambda: False,
    )

    monkeypatch.setattr(
        "backend.app.api.v1.endpoints.system.check_redis_connection",
        lambda: True,
    )

    response = client.get("/api/v1/system/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_password_hashing():
    password = "SmartLibTest123"

    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong", hashed)


def test_jwt_token():
    token = create_access_token("test-user")

    payload = decode_token(token)

    assert payload["sub"] == "test-user"
    assert payload["type"] == "access"


def test_sensitive_information(client):
    response = client.get("/api/v1/system/info")

    assert response.status_code == 200

    data = response.json()

    forbidden_keys = {
        "secret_key",
        "database_url",
        "gemini_api_key",
        "postgres_password",
    }

    response_keys = {key.lower() for key in data}

    assert not forbidden_keys.intersection(response_keys)


def test_invalid_endpoint(client):
    response = client.get("/invalid-endpoint")

    assert response.status_code == 404
