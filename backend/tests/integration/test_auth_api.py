from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import backend.app.models  # noqa: F401
from backend.app.core.security import hash_password
from backend.app.database.base import Base
from backend.app.database.session import engine, get_db
from backend.app.main import app
from backend.app.services.auth.token_service import hash_token

TABLES = Base.metadata.tables

BASE_URL = "/api/v1/auth"

TEST_PASSWORD = "SmartLib-Test-Password123!"
NEW_PASSWORD = "SmartLib-New-Password456!"


@pytest.fixture
def auth_context(monkeypatch):
    from backend.app.core.config import settings

    monkeypatch.setattr(settings, "SMTP_LOGIN_OTP", False)  # legacy password/token tests only
    connection = engine.connect()
    transaction = connection.begin()

    db = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    try:
        universities = TABLES["universities"]
        users = TABLES["users"]
        roles = TABLES["roles"]
        assignments = TABLES["user_roles"]

        university_id = db.scalar(
            select(universities.c.id).where(universities.c.code == "DEMO-UNI")
        )

        role_id = db.scalar(select(roles.c.id).where(roles.c.code == "student"))

        suffix = uuid4().hex[:12]
        username = f"test_student_{suffix}"

        user_id = db.execute(
            users.insert()
            .values(
                university_id=university_id,
                full_name="Authentication Test Student",
                username=username,
                email=f"{username}@example.com",
                password_hash=hash_password(TEST_PASSWORD),
                status="active",
                is_verified=True,
            )
            .returning(users.c.id)
        ).scalar_one()

        db.execute(
            assignments.insert().values(
                user_id=user_id,
                role_id=role_id,
            )
        )

        db.commit()

        def override_get_db():
            try:
                yield db
            except Exception:
                db.rollback()
                raise

        monkeypatch.setitem(
            app.dependency_overrides,
            get_db,
            override_get_db,
        )

        # Redis rate limiting is tested separately.
        monkeypatch.setattr(
            "backend.app.api.v1.endpoints.auth.enforce_rate_limit",
            lambda *args, **kwargs: None,
        )

        client = TestClient(app)

        try:
            yield {
                "client": client,
                "db": db,
                "username": username,
                "user_id": user_id,
                "password": TEST_PASSWORD,
            }
        finally:
            client.close()

    finally:
        db.close()
        transaction.rollback()
        connection.close()


def login(context, password=None):
    return context["client"].post(
        f"{BASE_URL}/login",
        json={
            "identifier": context["username"],
            "password": password or context["password"],
        },
    )


def get_tokens(context):
    response = login(context)

    assert response.status_code == 200

    return response.json()


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_successful_login(auth_context):
    response = login(auth_context)

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


def test_login_user_profile(auth_context):
    data = get_tokens(auth_context)

    assert data["user"]["username"] == (auth_context["username"])

    assert "student" in data["user"]["roles"]
    assert "super_admin" not in data["user"]["roles"]


def test_login_permissions(auth_context):
    data = get_tokens(auth_context)

    permissions = data["user"]["permissions"]

    assert "book.read" in permissions
    assert "ai.chat" in permissions
    assert "user.manage" not in permissions
    assert "system.manage" not in permissions


def test_password_hash_not_exposed(auth_context):
    data = get_tokens(auth_context)

    assert "password_hash" not in data["user"]
    assert "password" not in data["user"]


def test_invalid_password(auth_context):
    response = login(
        auth_context,
        password="IncorrectPassword123!",
    )

    assert response.status_code == 401


def test_unknown_user(auth_context):
    response = auth_context["client"].post(
        f"{BASE_URL}/login",
        json={
            "identifier": f"unknown_{uuid4().hex}",
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 401


def test_missing_password(auth_context):
    response = auth_context["client"].post(
        f"{BASE_URL}/login",
        json={"identifier": auth_context["username"]},
    )

    assert response.status_code == 422


def test_protected_profile(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].get(
        f"{BASE_URL}/me",
        headers=auth_headers(tokens["access_token"]),
    )

    assert response.status_code == 200

    assert response.json()["username"] == (auth_context["username"])


def test_profile_without_token(auth_context):
    response = auth_context["client"].get(f"{BASE_URL}/me")

    assert response.status_code == 401


def test_profile_with_invalid_token(auth_context):
    response = auth_context["client"].get(
        f"{BASE_URL}/me",
        headers=auth_headers("invalid-token"),
    )

    assert response.status_code == 401


def test_refresh_token_cannot_access_profile(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].get(
        f"{BASE_URL}/me",
        headers=auth_headers(tokens["refresh_token"]),
    )

    assert response.status_code == 401


def test_refresh_token_rotation(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert response.status_code == 200

    rotated = response.json()

    assert rotated["refresh_token"] != (tokens["refresh_token"])

    assert rotated["access_token"] != (tokens["access_token"])


def test_reused_refresh_token_rejected(auth_context):
    tokens = get_tokens(auth_context)

    payload = {"refresh_token": tokens["refresh_token"]}

    first = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json=payload,
    )

    second = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json=payload,
    )

    assert first.status_code == 200
    assert second.status_code == 401


def test_invalid_refresh_token(auth_context):
    response = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json={"refresh_token": "invalid-token"},
    )

    assert response.status_code == 401


def test_access_token_cannot_refresh(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json={"refresh_token": tokens["access_token"]},
    )

    assert response.status_code == 401


def test_logout(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/logout",
        headers=auth_headers(tokens["access_token"]),
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert response.status_code == 200


def test_refresh_after_logout(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/logout",
        headers=auth_headers(tokens["access_token"]),
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert response.status_code == 200

    refresh = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert refresh.status_code == 401


def test_refresh_token_hash_storage(auth_context):
    tokens = get_tokens(auth_context)

    table = TABLES["refresh_tokens"]

    stored = (
        auth_context["db"]
        .execute(
            select(table).where(
                table.c.token_hash == hash_token(tokens["refresh_token"])
            )
        )
        .mappings()
        .one()
    )

    assert len(stored["token_hash"]) == 64

    assert stored["token_hash"] != (tokens["refresh_token"])

    assert stored["revoked_at"] is None


def test_change_password(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/change-password",
        headers=auth_headers(tokens["access_token"]),
        json={
            "current_password": TEST_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )

    assert response.status_code == 200

    old_login = login(auth_context)

    assert old_login.status_code == 401

    new_login = login(
        auth_context,
        password=NEW_PASSWORD,
    )

    assert new_login.status_code == 200


def test_password_change_revokes_refresh_token(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/change-password",
        headers=auth_headers(tokens["access_token"]),
        json={
            "current_password": TEST_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )

    assert response.status_code == 200

    refresh = auth_context["client"].post(
        f"{BASE_URL}/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )

    assert refresh.status_code == 401


def test_incorrect_current_password(auth_context):
    tokens = get_tokens(auth_context)

    response = auth_context["client"].post(
        f"{BASE_URL}/change-password",
        headers=auth_headers(tokens["access_token"]),
        json={
            "current_password": "WrongPassword123!",
            "new_password": NEW_PASSWORD,
        },
    )

    assert response.status_code == 401


def test_suspended_account_login(auth_context):
    users = TABLES["users"]

    db = auth_context["db"]

    db.execute(
        users.update()
        .where(users.c.id == auth_context["user_id"])
        .values(status="suspended")
    )

    db.commit()
    db.expire_all()

    response = login(auth_context)

    assert response.status_code == 401


def test_suspended_account_access_token(auth_context):
    tokens = get_tokens(auth_context)

    users = TABLES["users"]

    db = auth_context["db"]

    db.execute(
        users.update()
        .where(users.c.id == auth_context["user_id"])
        .values(status="suspended")
    )

    db.commit()
    db.expire_all()

    response = auth_context["client"].get(
        f"{BASE_URL}/me",
        headers=auth_headers(tokens["access_token"]),
    )

    assert response.status_code == 401
