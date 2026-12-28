"""Registration, verification, single administrator and OTP checks with explicit fake services."""

import json
from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.api.v1.endpoints import email_auth, registration
from backend.app.core.authorization import AuthorizationService
from backend.app.core.config import settings
from backend.app.core.security import hash_password, verify_password
from backend.app.schemas.auth import CurrentUserResponse, TokenResponse
from scripts.check_single_admin import validate_admin_assignments


class Store:
    def __init__(self):
        self.data = {}
        self.ttls = {}

    def set(self, key, value, ex):
        self.data[key] = value
        self.ttls[key] = ex

    def get(self, key):
        return self.data.get(key)

    def getdel(self, key):
        return self.data.pop(key, None)

    def delete(self, key):
        self.data.pop(key, None)


@pytest.fixture
def context(monkeypatch):
    store = Store()
    sent = []
    for module in (registration, email_auth):
        monkeypatch.setattr(module, "get_redis_client", lambda: store)
        monkeypatch.setattr(module, "enforce_rate_limit", Mock())
        monkeypatch.setattr(module, "send_email", lambda *a, **kw: sent.append((a, kw)))
    monkeypatch.setattr(settings, "SMTP_LOGIN_OTP", True)
    monkeypatch.setattr(settings, "SMTP_ENABLED", True)
    monkeypatch.setattr(settings, "SELF_REGISTRATION_ENABLED", True)
    monkeypatch.setattr(settings, "REGISTRATION_EMAIL_DOMAIN", "")
    return store, sent, SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={})


def sample(**overrides):
    data = dict(full_name="New Student", username="new_student", email="new@example.com", password="safe-test-password")
    data.update(overrides)
    return data


@pytest.mark.parametrize("extra", [{"role":"super_admin"}, {"role":"librarian"}, {"university_id":str(uuid4())}, {"is_verified":True}])
def test_registration_rejects_privilege_fields(extra):
    with pytest.raises(ValidationError):
        registration.Register(**sample(**extra))


def test_registration_waits_for_confirm_and_creates_student(monkeypatch, context):
    store, sent, request = context
    db = Mock()
    university_id = uuid4()
    monkeypatch.setattr(registration, "university_for_registration", lambda db: university_id)
    monkeypatch.setattr(registration, "ensure_available", Mock())
    service = Mock()
    service.users.create.return_value = SimpleNamespace(id=uuid4(), username="new_student")
    monkeypatch.setattr(registration, "UserService", lambda db: service)
    registration.register(registration.Register(**sample()), request, db)
    service.users.create.assert_not_called()
    db.commit.assert_not_called()
    record = json.loads(next(iter(store.data.values())))
    assert "password" not in record and verify_password("safe-test-password", record["password_hash"])
    assert set(store.ttls.values()) == {1800}
    assert sent[0][0][0] == "new@example.com"
    token = urlparse(sent[0][1]["link"]).fragment.split("=", 1)[1]
    result = registration.verify_registration(email_auth.Token(token=token), request, db)
    assert "created" in result["message"]
    assert service.users.create.call_args.kwargs["is_verified"] is True
    assert service.users.create.call_args.kwargs["university_id"] == university_id
    service.assign_role.assert_called_once_with(service.users.create.return_value.id, "student", None)
    db.commit.assert_called_once()
    with pytest.raises(HTTPException) as exc:
        registration.verify_registration(email_auth.Token(token=token), request, db)
    assert exc.value.status_code == 400


def test_failed_smtp_removes_pending_registration(monkeypatch, context):
    store, _, request = context
    monkeypatch.setattr(registration, "university_for_registration", Mock())
    monkeypatch.setattr(registration, "ensure_available", Mock())
    monkeypatch.setattr(registration, "send_email", Mock(side_effect=RuntimeError("unavailable")))
    with pytest.raises(HTTPException) as exc:
        registration.register(registration.Register(**sample()), request, Mock())
    assert exc.value.status_code == 503 and not store.data


def test_registration_rejects_noninstitutional_email(monkeypatch, context):
    monkeypatch.setattr(settings, "REGISTRATION_EMAIL_DOMAIN", "college.edu")
    with pytest.raises(HTTPException) as exc:
        registration.registration_allowed("new@example.com")
    assert exc.value.status_code == 403


def test_registration_requires_otp(monkeypatch, context):
    monkeypatch.setattr(settings, "SMTP_LOGIN_OTP", False)
    with pytest.raises(HTTPException) as exc:
        registration.registration_allowed("new@example.com")
    assert exc.value.status_code == 503


@pytest.mark.parametrize("role", ["super_admin", "university_admin"])
def test_admin_cannot_grant_another_administrator_role(role):
    service = AuthorizationService(Mock())
    service.require_permission = Mock()
    service.roles.get_user_roles = Mock(return_value=["super_admin"])
    with pytest.raises(HTTPException) as exc:
        service.require_role_assignment(SimpleNamespace(id=uuid4()), role)
    assert exc.value.status_code == 403


@pytest.mark.parametrize("rows", [[], [("wrong", "super_admin", True)], [("smartlib_admin", "super_admin", False)], [("smartlib_admin", "super_admin", True), ("another", "university_admin", True)]])
def test_startup_refuses_non_single_admin(rows):
    with pytest.raises(RuntimeError):
        validate_admin_assignments(rows)


def test_startup_allows_only_seeded_admin():
    validate_admin_assignments([("smartlib_admin", "super_admin", True)])


def test_login_otp_no_tokens_until_valid_and_one_time(monkeypatch, context):
    store, sent, request = context
    user = SimpleNamespace(id=uuid4(), email="new@example.com", is_active=True, is_verified=True, password_hash=hash_password("safe-test-password"))
    repo = Mock()
    repo.get_by_identifier.return_value = user
    monkeypatch.setattr(email_auth, "UserRepository", lambda db: repo)
    db = Mock()
    db.scalar.return_value = user
    service = Mock()
    service.tokens.issue_tokens.return_value = TokenResponse(access_token="mock-access", refresh_token="mock-refresh", expires_in=1800)
    service.get_profile.return_value = CurrentUserResponse(id=user.id, full_name="Student", email=user.email, username="student", status="active", is_verified=True, roles=["student"])
    monkeypatch.setattr(email_auth, "AuthService", lambda db: service)
    challenge = email_auth.begin_login_otp("student", "safe-test-password", db)
    assert challenge.otp_required and "access_token" not in challenge.model_dump()
    service.tokens.issue_tokens.assert_not_called()
    code = sent[0][0][2].split("code is ")[1][:6]
    assert set(store.ttls.values()) == {300}
    wrong = "000000" if code != "000000" else "111111"
    with pytest.raises(HTTPException) as exc:
        email_auth.verify_login_otp(email_auth.VerifyLoginOTP(challenge_id=challenge.challenge_id, code=wrong), request, db)
    assert exc.value.status_code == 400
    service.tokens.issue_tokens.assert_not_called()
    result = email_auth.verify_login_otp(email_auth.VerifyLoginOTP(challenge_id=challenge.challenge_id, code=code), request, db)
    assert result.access_token == "mock-access"
    with pytest.raises(HTTPException):
        email_auth.verify_login_otp(email_auth.VerifyLoginOTP(challenge_id=challenge.challenge_id, code=code), request, db)
    service.tokens.issue_tokens.assert_called_once()
